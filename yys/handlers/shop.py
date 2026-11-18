"""商店每日免费礼包。"""
from dataclasses import dataclass

from ..navigation import Scene
from ..steps import wait_for
from ..ui import locator
from .common import Handler, HandlerRun, navigate, press


@dataclass
class GiftRun(HandlerRun):
    claimed: bool | None = False


def gift_shelf(tick):
    if tick.match(locator('shop_gifts', '免费礼包')):
        return True
    return all(tick.match(locator('shop_gifts', key)) for key in ('首格每日礼包', '首格魂玉标价'))


class GiftHandler(Handler):
    run_type = GiftRun

    def start(self, s, run):
        if not (yield from wait_for(s, gift_shelf, self.settings.wait_timeout_ms)):
            raise TimeoutError('未识别到免费领取按钮或已上架的付费每日礼包')
        if not s.tick.match(locator('shop_gifts', '免费礼包')):
            return self.return_home
        return self.claim

    def claim(self, s, run):
        run.claimed = None
        yield from press(s, 'shop_gifts', '免费礼包')
        reward = locator('reward_dialog', '商店购买_获得奖励')
        if not (yield from wait_for(s, lambda tick: tick.match(reward), self.settings.wait_timeout_ms)):
            raise TimeoutError('已点击免费礼包，未见奖励弹窗，领取结果未知')
        run.claimed = True
        self.explain(s, '已看到免费礼包奖励', evidence='reward')
        yield from press(s, 'reward_dialog', '商店购买_获得奖励')
        return self.return_home

    def return_home(self, s, run):
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        return self.finish(reason='已领取免费礼包' if run.claimed else '未发现可领取礼包',
                           available=run.claimed, claimed=run.claimed)
