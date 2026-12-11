"""商店每日免费礼包。"""
from dataclasses import dataclass, field
import re

from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import ocr_rows, stable_reading, unique_text_row, wait_for
from ..ui import click, locator
from ..ui.screens.shop.specialty_shop import SpecialtyShopUI, tab_box
from .common import Handler, HandlerRun, Status, navigate
from .specialty_shop import card_labels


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
    extra_claims: list[dict] = field(default_factory=list)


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


def gift_tab_open(tick, name):
    labels = {text for text, _ in ocr_rows(tick.match(SpecialtyShopUI.礼包页标题))}
    if name in labels or f'{name}礼包' in labels:
        return True
    box = tab_box(tick, (name,))
    highlight = tick.match(locator('weekly_shop', '已选分类')).box if box else None
    return bool(highlight and highlight[1] <= box[1] + box[3] / 2 <= highlight[1] + highlight[3])


def free_cards(tick, tab):
    if not gift_tab_open(tick, tab):
        return None
    rows = ocr_rows(tick.match(SpecialtyShopUI.商品清单))
    if not rows:
        return None
    cards = []
    for name, box in rows:
        if not re.fullmatch(r'.{1,22}(?:礼包|补给|福利|赠礼)', name):
            continue
        card = card_labels(rows, box)
        values = {text for text, _ in card}
        if (values & {'已领取', '已售罄'} or any(re.search(r'魂玉|勾玉|充值|[¥￥]|人民币', text)
                                           for text, _ in card)):
            continue
        button = unique_text_row(card, '免费领取') or (
            unique_text_row(card, '领取') if '免费' in values else unique_text_row(card, '免费'))
        if button:
            cards.append((name, tuple(button)))
    return tuple(cards), tuple((text, tuple(box)) for text, box in rows)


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
        tabs = getattr(self.settings, 'gift_tabs', ())
        if tabs:
            try:
                yield from navigate(s, self.navigator, Scene.SHOP_GIFT, self.settings.wait_timeout_ms)
                for name in tabs:
                    yield from self.extra_tab(s, run, name)
                if gift_tab_open(s.tick, tabs[-1]) and click(s.tick, '商店购买', '返回庭院'):
                    yield CONTINUE
            except (TimeoutError, RuntimeError) as exc:
                return self.gift_result(run, error=str(exc))
        try:
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        except TimeoutError:
            reason = '已确认免费礼包领取' if run.claimed else GIFT_STATES[run.gift_state]
            return self.gift_result(run, error=f'{reason}，未能返回庭院')
        return self.gift_result(run)

    def extra_tab(self, s, run, tab):
        timeout = self.settings.wait_timeout_ms
        if not gift_tab_open(s.tick, tab):
            box = yield from stable_reading(s, lambda t: tab_box(t, (tab,)), timeout)
            if not box:
                raise TimeoutError(f'未找到礼包屋页签「{tab}」')
            s.tick.click_area(box)
            yield CONTINUE
        claimed = set()
        previous = None
        swipes = 0
        while True:
            result = yield from stable_reading(s, lambda t: free_cards(t, tab), timeout)
            if result is None:
                raise TimeoutError(f'无法核对礼包屋「{tab}」的货架')
            offers, labels = result
            if not offers:
                if labels == previous or swipes >= 3:
                    return
                previous = labels
                swipes += 1
                s.tick.swipe([(645, 510), (645, 195)], duration=580)
                yield CONTINUE
                continue
            name, button = offers[0]
            if name in claimed:
                raise RuntimeError(f'「{name}」领取后仍显示免费，已停止重复操作')
            s.tick.click_area(button)
            yield CONTINUE
            def receipt(tick):
                popup = tick.match(locator('reward_dialog', SHOP_REWARD)) or tick.match(SpecialtyShopUI.礼包回执)
                if popup:
                    return 'popup', tuple(popup.box)
                if gift_tab_open(tick, tab):
                    items = ocr_rows(tick.match(SpecialtyShopUI.商品清单))
                    title = unique_text_row(items, name)
                    if title and any(text == '已领取' for text, _ in card_labels(items, title)):
                        return 'stamp', ()
            proof = yield from stable_reading(s, receipt, timeout)
            if not proof:
                raise TimeoutError(f'已领取「{name}」，结果未知')
            claimed.add(name)
            run.extra_claims.append({'tab': tab, 'product': name, 'receipt': proof[0]})
            if proof[0] == 'popup':
                s.tick.click_area(proof[1])
                yield CONTINUE

    def gift_result(self, run, *, error=''):
        details = {'gift_state': run.gift_state, 'available': run.gift_state == 'claimable', 'claimed': run.claimed}
        if getattr(self.settings, 'gift_tabs', ()):
            details['extra_claims'] = run.extra_claims
        if run.receipt:
            details['receipt'] = run.receipt
        if error:
            return self.finish(Status.FAILED, error, **details)
        if run.extra_claims:
            count = len(run.extra_claims) + int(bool(run.claimed))
            return self.finish(reason=f'已确认领取 {count} 份免费礼包', end_location='courtyard', **details)
        return self.finish(reason='已领取免费礼包' if run.claimed else GIFT_STATES[run.gift_state],
                           end_location='courtyard', **details)
