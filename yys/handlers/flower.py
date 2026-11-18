"""花合战任务奖励。"""
from maaplus import CONTINUE

from ..navigation import Scene
from ..routes import area
from ..steps import now
from ..ui import locator
from .common import Handler, navigate, press, settle


class FlowerHandler(Handler):
    def start(self, s, run):
        area(s.tick, '一键每日', '花合战任务页签区域')
        yield CONTINUE
        started = now(s.tick)
        claim = locator('flower', '全部领取')
        heading = locator('flower', '花合战问号')
        while now(s.tick) - started < 1500:
            # The active claim button and Flower heading can both be visible before the EXP marker matches.
            if s.tick.match(claim) and (s.tick.match(heading) or self.task_page(s.tick)):
                break
            yield CONTINUE
        return self.claim

    @staticmethod
    def task_page(tick):
        return bool(tick.match(locator('flower', '花合战经验图色')))

    def claim(self, s, run):
        claimed = bool(s.tick.match(locator('flower', '全部领取')))
        if claimed:
            yield from press(s, 'flower', '全部领取')
            yield from settle(s, 'reward_dialog', ('一键每日_获得奖励',),
                              lambda tick: self.task_page(tick) and not tick.match(locator('flower', '全部领取')),
                              timeout=self.settings.wait_timeout_ms)
        elif not self.task_page(s.tick):
            raise RuntimeError('Flower task page not recognized')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='free tasks claimed' if claimed else 'nothing claimable')
