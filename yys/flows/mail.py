"""Claim-only mailbox. No read/delete/enable-illustration actions."""
from .common import Flow, Status, clear_rewards, navigate, press, settle
from ..navigation import Scene
from ..ui import any_hit, locator


class MailFlow(Flow):
    def run(self, s):
        claimed = bool(s.tick.match(locator('领取邮箱', '一键领取')))
        if claimed:
            self.explain(s, '邮箱里有可领的附件：点「一键领取」并确认（只领取，不读、不删邮件）')
            yield from press(s, '领取邮箱', '一键领取')
            yield from press(s, '领取邮箱', '全部领取确定')
            yield from settle(s, '领取邮箱', ('获得奖励',),
                              lambda tick: any_hit(tick, '领取邮箱', ('一键已读', '删除已读', '无邮件')))
        else:
            self.explain(s, '邮箱里没有「一键领取」，没有可领的附件，直接返回庭院')
        # Completed means the free claim flow completed, not that mail was erased.
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        if claimed:
            # The reward popup can appear after the mailbox already looks settled.
            yield from clear_rewards(s)
            yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.COMPLETED, 'claimed' if claimed else 'no claimable mail', claimed=claimed)
