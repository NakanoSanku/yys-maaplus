"""Claim-only mailbox. No read/delete/enable-illustration actions."""
from .common import Flow, Status, navigate, press, settle
from ..navigation import Scene
from ..ui import any_hit, locator


class MailFlow(Flow):
    def run(self, s):
        claimed = bool(s.tick.match(locator('领取邮箱', '一键领取')))
        if claimed:
            yield from press(s, '领取邮箱', '一键领取')
            yield from press(s, '领取邮箱', '全部领取确定')
            yield from settle(s, '领取邮箱', ('获得奖励',),
                              lambda tick: any_hit(tick, '领取邮箱', ('一键已读', '删除已读', '无邮件')))
        # Completed means the free claim flow completed, not that mail was erased.
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.COMPLETED, 'claimed' if claimed else 'no claimable mail', claimed=claimed)
