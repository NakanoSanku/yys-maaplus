"""核对首领绘卷的微信入口、分享反馈和领奖回执。"""
from dataclasses import dataclass

from maaplus import CONTINUE, NavigationState

from ..navigation import Scene, detect_scene_among, navigation_overlay_suffix
from ..steps import InputGate, now, transition
from ..ui import click, locator
from .common import REWARD_OVERLAY, Handler, HandlerResult, HandlerRun, Status, navigate


BOOK_PAGES = (Scene.SHARE, Scene.PAINTING)
RETURN_PAGES = (*BOOK_PAGES, Scene.GALLERY_DETAIL, Scene.GALLERY, Scene.COURTYARD)
CLIENT_MISSING = locator('share', '分享客户端未安装')
WECHAT_QR = locator('wechat_qr', '分享蓝票_微信关闭')
REWARD = locator('reward_dialog', '一键每日_获得奖励')


@dataclass
class ShareRun(HandlerRun):
    qr_seen: bool = False
    qr_visible: bool = False
    outcome: HandlerResult | None = None


class ShareHandler(Handler):
    run_type = ShareRun

    @property
    def current_phase(self):
        run = self.last_run
        phase = run.phase if run else None
        if phase == self.wait_feedback and run.qr_visible:
            return 'SHARE_CLOSE_QR'
        return {
            self.start: 'SHARE_OPEN_ENTRY',
            self.wait_feedback: 'SHARE_WAIT_FEEDBACK',
            self.settle_reward: 'SHARE_REWARD',
            self.return_home: 'SHARE_RETURN_HOME',
        }.get(phase)

    def start(self, s, run):
        started = now(s.tick)
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if click(s.tick, *REWARD_OVERLAY):
                yield CONTINUE
                continue
            if s.tick.match(CLIENT_MISSING) and detect_scene_among(self.navigator, s.tick, BOOK_PAGES):
                return self.client_missing(run)
            if s.tick.match(WECHAT_QR):
                if not detect_scene_among(self.navigator, s.tick, BOOK_PAGES):
                    return self.conclude(run, 'qr_origin_unconfirmed', Status.SKIPPED,
                                         '未确认二维码来自首领绘卷，请返回绘卷后再启动', leave=False)
                run.qr_seen = True
                return self.wait_feedback
            if self.navigator.ensure(Scene.SHARE, s.tick) is NavigationState.READY:
                if click(s.tick, 'share', '绘卷微信按钮'):
                    yield CONTINUE
                    return self.wait_feedback
            yield CONTINUE
        reason = '未确认首领绘卷微信入口' + navigation_overlay_suffix(s.tick)
        return self.conclude(run, 'entry_unconfirmed', Status.FAILED, reason, leave=False)

    def wait_feedback(self, s, run):
        started = now(s.tick)
        wait = self.settings.wait_timeout_ms
        book_wait = min(wait, self.settings.feedback_wait_seconds * 1000)
        returned_at = None
        close = InputGate()
        while True:
            current = now(s.tick)
            expired = current - started >= wait
            if s.tick.match(CLIENT_MISSING):
                return self.client_missing(run)
            run.qr_visible = bool(s.tick.match(WECHAT_QR))
            if run.qr_visible:
                run.qr_seen = True
                if expired:
                    break
                returned_at = None
                try:
                    close.click(s.tick, 'wechat_qr', '分享蓝票_微信关闭', limit=2)
                except TimeoutError:
                    return self.conclude(run, 'qr_unclosed', Status.FAILED, '未确认绘卷分享二维码已关闭', leave=False)
                yield CONTINUE
                continue
            close.previous = None
            if s.tick.match(REWARD):
                return self.settle_reward
            if detect_scene_among(self.navigator, s.tick, RETURN_PAGES):
                if returned_at is None:
                    returned_at = current
                if current - returned_at >= book_wait:
                    if run.qr_seen:
                        return self.conclude(run, 'returned_without_reward', Status.SKIPPED, '已退出绘卷二维码，未收到分享奖励')
                    return self.conclude(run, 'feedback_unconfirmed', Status.SKIPPED, '点击微信后未确认绘卷分享反馈')
            else:
                returned_at = None
            if expired:
                break
            yield CONTINUE
        if run.qr_visible:
            return self.conclude(run, 'qr_unclosed', Status.FAILED, '未确认绘卷分享二维码已关闭', leave=False)
        return self.conclude(run, 'feedback_unconfirmed', Status.FAILED, '未识别绘卷分享结果', leave=False)

    def settle_reward(self, s, run):
        def returned(tick):
            return not tick.match(REWARD) and detect_scene_among(self.navigator, tick, RETURN_PAGES)

        dismissed = yield from transition(s, 'reward_dialog', '一键每日_获得奖励', returned,
                                          attempts=2, timeout=min(3000, self.settings.wait_timeout_ms),
                                          first_target_stable=True)
        if not dismissed:
            return self.conclude(run, 'reward', Status.FAILED, '已收到分享奖励，未确认奖励弹窗关闭', leave=False)
        return self.conclude(run, 'reward', Status.COMPLETED, '已确认绘卷分享奖励')

    def client_missing(self, run):
        return self.conclude(run, 'client_missing', Status.SKIPPED, '游戏提示未安装微信客户端')

    def conclude(self, run, state, status, reason, *, leave=True):
        details = {'share_state': state, 'rewarded': state == 'reward', 'qr_seen': run.qr_seen}
        if state == 'reward':
            details['receipt'] = 'scroll_share_reward'
        run.outcome = self.finish(status, reason, **details)
        return self.return_home if leave else run.outcome

    def return_home(self, s, run):
        try:
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        except (RuntimeError, TimeoutError) as error:
            run.outcome.details.update(returned_to_courtyard=False, cleanup_error=str(error))
            run.outcome.reason += '，清理未能返回庭院'
            if not run.outcome.details['rewarded']:
                run.outcome.status = Status.FAILED
        return run.outcome
