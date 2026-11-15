"""Dismiss existing agency rewards. Bulk completion is unconditionally disabled."""
from maaplus import CONTINUE
from .common import Flow, Status, navigate
from ..navigation import Scene
from ..steps.common import now
from ..steps.settlement import step, Outcome
from ..ui import click, locator


class AgencyFlow(Flow):
    def run(self, s):
        pending = bool(s.tick.match(locator('庭院事务', '领取成功界面')))
        if not pending:
            # Round 3 evidence: 完成 labels include summon/feed/delegate actions.
            # Neither this marker nor a zero currency price proves reward-only.
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            self.finish(Status.SKIPPED, 'bulk agency completion may summon/spend; disabled')
            return
        started = now(s.tick)
        cancelled = False
        reward = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if click(s.tick, '庭院事务', '一键完成取消'):
                cancelled = True
                yield CONTINUE
                continue
            if step(s.tick, success=('通用达摩奖励',), failure=()) is not Outcome.NONE:
                reward = True
                yield CONTINUE
                continue
            if click(s.tick, '一键每日', '获得奖励'):
                reward = True
                yield CONTINUE
                continue
            if click(s.tick, '一键每日', '截图分享'):
                yield CONTINUE
                continue
            handled = False
            for key in ('庭院事务欧皇红叉', '签到界面红叉', '签到界面红叉一', '领取成功界面'):
                if click(s.tick, '庭院事务', key):
                    reward |= key == '领取成功界面'
                    handled = True
                    break
            if handled:
                yield CONTINUE
                continue
            if self.navigator.detect(s.tick) in (Scene.COURTYARD_AGENCY, Scene.COURTYARD) and now(s.tick) - started >= 5000:
                break
            yield CONTINUE
        else:
            raise TimeoutError('Agency result unknown')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.SKIPPED if cancelled else Status.COMPLETED,
                    'experience extraction cancelled' if cancelled else 'existing reward summary dismissed', reward_seen=reward)
