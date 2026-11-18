"""花合战任务奖励。"""
from maaplus import CONTINUE

from ..navigation import Scene
from ..routes import area
from ..ui import locator
from .common import Handler, navigate, press, settle


class FlowerHandler(Handler):
    def start(self, s, run):
        area(s.tick, '一键每日', '花合战任务页签区域')
        yield CONTINUE
        yield from s.sleep(1500)
        return self.claim

    def claim(self, s, run):
        claimed = bool(s.tick.match(locator('flower', '全部领取')))
        if claimed:
            yield from press(s, 'flower', '全部领取')
            yield from settle(s, 'reward_dialog', ('一键每日_获得奖励',),
                              lambda tick: bool(tick.match(locator('flower', '花合战经验图色'))))
        elif not s.tick.match(locator('flower', '花合战经验图色')):
            raise RuntimeError('Flower task page not recognized')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='free tasks claimed' if claimed else 'nothing claimable')
