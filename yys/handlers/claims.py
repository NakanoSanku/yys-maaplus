"""Daily claims: row selection, mailbox and claim execution."""
from dataclasses import dataclass

from yys.handlers.common import center, Handler, HandlerRun, Status, clear_rewards, navigate, press, settle
from yys.navigation import Scene
from yys.ui import any_hit, locator, click
from yys.ui.screens.daily.agency import AgencyUI
from maaplus import CONTINUE
from yys.steps import now
from yys.steps import step, Outcome


FREE_ROWS = {
    'signin': ('每日一签', '每日签到'),
    'courtyard_bonus': ('周末加成补给', '永久勾玉卡'),
}


def claim_row(labels, buttons, allowed):
    """OCR observations are (text, xywh); require an exact whitelisted row label."""
    for text, box in labels:
        if text.replace(' ', '') not in allowed:
            continue
        y = center(box)[1]
        aligned = [button for label, button in buttons if label in ('完成', '领取')
                   and 970 <= button[0] <= 1130 and abs(center(button)[1] - y) <= 40]
        if len(aligned) == 1:
            return aligned[0]
    return None


@dataclass
class MailRun(HandlerRun):
    claimed: bool = False


class MailHandler(Handler):
    run_type = MailRun

    def start(self, s, run):
        run.claimed = bool(s.tick.match(locator('mail', '一键领取')))
        if run.claimed:
            self.explain(s, '邮箱里有可领的附件：点「一键领取」并确认（只领取，不读、不删邮件）')
            yield from press(s, 'mail', '一键领取')
            yield from press(s, 'mail_claim_confirm', '全部领取确定')
            return self.settlement
        self.explain(s, '邮箱里没有「一键领取」，没有可领的附件，直接返回庭院')
        return self.leave

    def settlement(self, s, run):
        yield from settle(s, 'reward_dialog', ('领取邮箱_获得奖励',),
                          lambda tick: any_hit(tick, 'mail', ('一键已读', '删除已读', '无邮件')))
        return self.leave

    def leave(self, s, run):
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        if run.claimed:
            # The reward popup can appear after the mailbox already looks settled.
            yield from clear_rewards(s)
            yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(Status.COMPLETED, 'claimed' if run.claimed else 'no claimable mail',
                           claimed=run.claimed)


class FreeRowHandler(Handler):
    def __init__(self, settings, navigator, key):
        super().__init__(settings, navigator)
        self.key = key

    def start(self, s, run):
        if click(s.tick, 'agency', '日常未点击'):
            yield CONTINUE
        # Initial agency page can be an empty loading shell; wait for content.
        labels = '」或「'.join(FREE_ROWS[self.key])
        self.explain(s, f'打开庭院事务，按名称找「{labels}」这一行，只点这一行的「完成」（不用一键完成）')
        yield from s.sleep(3000)
        return self.select_row

    def select_row(self, s, run):
        labels = '」或「'.join(FREE_ROWS[self.key])
        for page in range(10):
            if self.navigator.detect(s.tick) is not Scene.COURTYARD_AGENCY:
                raise RuntimeError('Agency page disappeared while selecting a free row')
            result = s.tick.match(AgencyUI.agency_rows)
            observations = list(zip(result.texts, result.boxes))
            target = claim_row(observations, observations, FREE_ROWS[self.key])
            if target:
                self.explain(s, f'找到「{labels}」，点这一行的「完成」领取')
                s.tick.click_area(target)
                yield CONTINUE
                return self.confirm_claim
            self.explain(s, f'这一屏没有可领的「{labels}」，向下滑（第 {page + 1}/10 次）')
            s.tick.swipe([(900, 580), (900, 220)], duration=650)
            yield CONTINUE
            yield from s.sleep(1000)
        self.explain(s, f'滑了 10 屏都没有可领的「{labels}」（可能今天已领），跳过')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(Status.SKIPPED, 'no individually recognized free row', flow=self.key)

    def confirm_claim(self, s, run):
        yield from self.reward(s)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='individual free row reward observed', flow=self.key)

    def reward(self, s):
        started = now(s.tick)
        observed = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if step(s.tick, success=('通用达摩奖励',), failure=(), intermediate=()) is not Outcome.NONE:
                observed = True
                yield CONTINUE
                continue
            if click(s.tick, 'reward_dialog', '一键每日_获得奖励'):
                if not observed:
                    self.explain(s, '出现「获得奖励」，领取成功，关掉弹窗')
                observed = True
                yield CONTINUE
                continue
            if click(s.tick, 'share', '截图分享'):
                yield CONTINUE
                continue
            handled = False
            for key in ('签到界面红叉', '签到界面红叉一'):
                if click(s.tick, '庭院事务', key):
                    handled = True
                    break
            if handled:
                # Live 2026-11-16: claiming 每日一签 shows only the sign-in card (no 获得奖励
                # popup); the card appears only after the row was claimed, so closing it confirms.
                if not observed:
                    self.explain(s, '出现签到卡片（这就是领取结果），关掉它，视为已领取')
                observed = True
                yield CONTINUE
                continue
            if observed and self.navigator.detect(s.tick) is Scene.COURTYARD_AGENCY:
                return
            yield CONTINUE
        self.explain(s, '点了「完成」但一直没看到奖励或签到卡片；为免重复领取，不再点第二次')
        raise TimeoutError('Individual daily claim reward unconfirmed; no repeat click')
