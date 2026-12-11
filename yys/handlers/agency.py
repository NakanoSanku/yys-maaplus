"""庭院事务一键完成与领取回执处理。"""
from dataclasses import dataclass

from maaplus import CONTINUE
from .common import Handler, HandlerResult, HandlerRun, Status, navigate
from ..navigation import Scene, detect_scene_among
from ..routes import close_agency_reward
from ..steps import close_signin_card, now, step, Outcome, wait_for
from ..ui import click, click_any, locator
from ..ui.screens.common.reward_dialog import agency_reward_visible

MAX_CANCELS = 2   # Auto.js config.取消弹窗最大次数
AGENCY_RECEIPT = 'agency_success'


@dataclass
class AgencyRun(HandlerRun):
    submitted: bool = False
    outcome: HandlerResult | None = None


class AgencyHandler(Handler):
    run_type = AgencyRun

    @property
    def current_phase(self):
        phase = self.last_run.phase if self.last_run else None
        return {
            self.start: 'AGENCY_ENTRY',
            self.claim: 'AGENCY_CHECK_COMPLETION',
            self.settlement: 'AGENCY_SETTLEMENT',
            self.return_home: 'AGENCY_RETURN',
        }.get(phase)

    def start(self, s, run):
        while close_signin_card(s.tick):
            yield CONTINUE
        if agency_reward_visible(s.tick):
            return self.settlement
        yield from navigate(s, self.navigator, Scene.COURTYARD_AGENCY, self.settings.wait_timeout_ms)
        return self.claim

    def claim(self, s, run):
        if not (yield from self.daily_tab(s)):
            run.outcome = self.finish(Status.SKIPPED, '未识别到日常页签')
            return self.return_home
        complete = locator('agency', '庭院事务完成')

        def ready_to_settle(tick):
            return not close_signin_card(tick) and (tick.match(complete) or agency_reward_visible(tick))

        if not (yield from wait_for(s, ready_to_settle, min(5000, self.settings.wait_timeout_ms))):
            run.outcome = self.finish(Status.SKIPPED, '没有可完成的事务')
            return self.return_home
        if not agency_reward_visible(s.tick):
            if not (s.tick.match(locator('agency', '日常已点击')) and click(s.tick, 'agency', '一键完成')):
                raise RuntimeError('未能点击庭院事务的一键完成按钮')
            run.submitted = True
            yield CONTINUE
        return self.settlement

    def settlement(self, s, run):
        started = now(s.tick)
        cancels = 0
        cancel_after = started
        settled_scene = None
        reward = False
        receipt = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if close_signin_card(s.tick):
                started = now(s.tick)
                yield CONTINUE
                continue
            if close_agency_reward(s.tick):
                if not receipt:
                    self.explain(s, '已确认庭院事务领取成功')
                    started = now(s.tick)
                reward = receipt = True
                yield CONTINUE
                continue
            if s.tick.match(locator('agency_confirm', '一键完成取消')):
                settled_scene = None
                if now(s.tick) >= cancel_after and cancels < MAX_CANCELS and click(s.tick, 'agency_confirm', '一键完成取消'):
                    cancels += 1
                    started = now(s.tick)
                    cancel_after = started + 1500
                    if cancels == 1:
                        self.explain(s, '已取消一键完成确认框')
                yield CONTINUE
                continue
            if step(s.tick, success=('通用达摩奖励',), failure=()) is not Outcome.NONE:
                reward = True
                yield CONTINUE
                continue
            if click(s.tick, 'reward_dialog', '一键每日_获得奖励'):
                reward = True
                yield CONTINUE
                continue
            if click(s.tick, 'share', '截图分享'):
                yield CONTINUE
                continue
            handled = False
            for key in ('庭院事务欧皇红叉', '签到界面红叉', '签到界面红叉一'):
                if click(s.tick, '庭院事务', key):
                    handled = True
                    break
            if handled:
                yield CONTINUE
                continue
            scene = detect_scene_among(self.navigator, s.tick, (Scene.COURTYARD_AGENCY, Scene.COURTYARD))
            if scene and (not run.submitted or receipt):
                break
            cleared = scene is Scene.COURTYARD or (scene is Scene.COURTYARD_AGENCY
                      and s.tick.match(locator('agency', '日常已点击'))
                      and (s.tick.match(locator('agency', '一键完成')) or reward or (not cancels and now(s.tick) - started >= 2500))
                      and not s.tick.match(locator('agency', '庭院事务完成')))
            if cleared and settled_scene is scene:
                break
            settled_scene = scene if cleared else None
            yield CONTINUE
        else:
            if receipt:
                raise TimeoutError('已确认庭院事务领取成功，但未能退出结算')
            raise TimeoutError('庭院事务处理后未确认领取结果')
        evidence = {'receipt': AGENCY_RECEIPT} if receipt else {}
        if run.submitted:
            cancelled = bool(cancels and not reward)
            run.outcome = self.finish(Status.SKIPPED if cancelled else Status.COMPLETED,
                                      'experience extraction cancelled' if cancelled else '一键完成已执行',
                                      reward_seen=reward, cancels=cancels, **evidence)
        else:
            run.outcome = self.finish(Status.SKIPPED if cancels else Status.COMPLETED,
                                      'experience extraction cancelled' if cancels else 'existing reward summary dismissed',
                                      reward_seen=reward, **evidence)
        return self.return_home

    def return_home(self, s, run):
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        return run.outcome

    def daily_tab(self, s):
        started = now(s.tick)
        next_action = started
        daily = locator('agency', '日常已点击')
        complete = locator('agency', '一键完成')
        actions = ('庭院事务欧皇红叉', '签到界面红叉', '签到界面红叉一', '日常未点击')
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if close_signin_card(s.tick):
                yield CONTINUE
                continue
            if (s.tick.match(daily) and s.tick.match(complete)) or agency_reward_visible(s.tick):
                return True
            if now(s.tick) >= next_action and click_any(s.tick, '庭院事务', actions):
                next_action = now(s.tick) + 800
            yield CONTINUE
        return False
