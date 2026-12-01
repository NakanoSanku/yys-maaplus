"""商店每日免费礼包。"""
from dataclasses import dataclass

from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import wait_for
from ..ui import click, locator
from .common import Handler, HandlerRun, Status, navigate


GIFT_STATES = {
    'claimable': '有可领取的免费礼包',
    'already_claimed': '今日免费礼包已领',
    'paid_only': '未发现可领取礼包',
}
RECEIPT_MESSAGES = {
    'reward': '已看到免费礼包奖励',
    'claimed_stamp': '已核对免费礼包的领取印章',
}
SHOP_REWARD = '商店购买_获得奖励'


@dataclass
class GiftRun(HandlerRun):
    gift_state: str = ''
    claimed: bool | None = False
    receipt: str = ''


def gift_offer(tick):
    return bool(tick.match(locator('shop_gifts', '每日礼包弹窗边框')) and tick.match(locator('shop_gifts', '每日礼包')))


def claimed_stamp(tick):
    return gift_offer(tick) and tick.match(locator('shop_gifts', '免费一列已领取'))


def shelf_state(tick):
    if not tick.match(locator('shop_gifts', '首格每日礼包')):
        return ''
    free = bool(tick.match(locator('shop_gifts', '首格免费领取')))
    paid = bool(tick.match(locator('shop_gifts', '首格魂玉标价')))
    if free == paid:
        return ''
    return 'claimable' if free else 'paid_only'


def gift_shelf(tick):
    return bool(shelf_state(tick))


class GiftHandler(Handler):
    run_type = GiftRun

    @property
    def current_phase(self):
        phase = self.last_run.phase if self.last_run else None
        return f'SHOP_GIFT_{phase.__name__.upper()}' if phase else None

    def start(self, s, run):
        if not claimed_stamp(s.tick):
            yield from navigate(s, self.navigator, Scene.SHOP_GIFT, self.settings.wait_timeout_ms)
        return self.inspect

    def inspect(self, s, run):
        previous = ''

        def confirmed(tick):
            nonlocal previous
            if gift_offer(tick):
                state = 'already_claimed' if tick.match(locator('shop_gifts', '免费一列已领取')) else ''
            else:
                state = shelf_state(tick)
            if state and state == previous:
                run.gift_state = state
                return True
            previous = state
            return False

        if not (yield from wait_for(s, confirmed, self.settings.wait_timeout_ms)):
            raise TimeoutError('未识别到免费领取按钮或已上架的付费每日礼包')
        if run.gift_state == 'claimable':
            return self.claim
        return self.return_home

    def claim(self, s, run):
        if shelf_state(s.tick) != 'claimable' or not click(s.tick, 'shop_gifts', '首格免费领取'):
            raise RuntimeError('未能提交免费礼包领取')
        run.claimed = None
        yield CONTINUE
        return self.verify_claim

    def verify_claim(self, s, run):
        prior_stamp = False
        reward = locator('reward_dialog', SHOP_REWARD)

        def confirmed(tick):
            nonlocal prior_stamp
            stamp = bool(claimed_stamp(tick))
            if stamp and prior_stamp:
                run.receipt = 'claimed_stamp'
            elif not stamp and tick.match(reward):
                run.receipt = 'reward'
            prior_stamp = stamp
            return bool(run.receipt)

        if not (yield from wait_for(s, confirmed, self.settings.wait_timeout_ms)):
            return self.gift_result(run, error='已点击免费礼包，未见奖励回执或领取印章，领取结果未知')
        run.claimed = True
        self.explain(s, RECEIPT_MESSAGES[run.receipt], evidence=run.receipt)
        if run.receipt == 'reward':
            try:
                click(s.tick, 'reward_dialog', SHOP_REWARD)
            except RuntimeError:
                return self.gift_result(run, error='已确认免费礼包领取，关闭奖励弹窗失败')
            yield CONTINUE
        return self.return_home

    def return_home(self, s, run):
        try:
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        except TimeoutError:
            reason = '已确认免费礼包领取' if run.claimed else GIFT_STATES[run.gift_state]
            return self.gift_result(run, error=f'{reason}，未能返回庭院')
        return self.gift_result(run)

    def gift_result(self, run, *, error=''):
        details = {'gift_state': run.gift_state, 'available': run.gift_state == 'claimable', 'claimed': run.claimed}
        if run.receipt:
            details['receipt'] = run.receipt
        if error:
            return self.finish(Status.FAILED, error, **details)
        return self.finish(reason='已领取免费礼包' if run.claimed else GIFT_STATES[run.gift_state],
                           end_location='courtyard', **details)
