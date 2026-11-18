"""Task-local policies, state and execution for shop."""
from dataclasses import dataclass, field
from enum import Enum, auto
from datetime import datetime, timezone, timedelta
from maaplus import CONTINUE
from yys.handlers.common import Handler, HandlerRun, navigate, press
from yys.navigation import Scene
from yys.persistence import Journal
from yys.steps import now
from yys.ui import locator


class PurchaseAction(Enum):
    ALL = auto()
    BUY = auto()
    REWARD = auto()
    WAIT = auto()


CURRENCIES = ('金币购买', '勋章购买', '友情点购买', '功勋购买')
PRODUCTS = {
    '特殊': ('御灵门票',),
    '勋章': ('神秘符咒', '御行达摩', '随机六星御魂', '式神挑战券', '奉为达摩', '100体力'),
    '友情页': ('奉为达摩',),
    '功勋商店': ('功勋_功勋礼包', '功勋_经验手札', '功勋_奉为达摩', '功勋_神秘的符咒',
                 '功勋_随机六星', '功勋_碎片礼包', '功勋_皮肤券'),
}


def choose(visible, *, selected_all=False, submitted=False):
    if '获得奖励' in visible or '购买成功' in visible:
        return PurchaseAction.REWARD
    if submitted:
        return PurchaseAction.WAIT
    if '全买' in visible and not selected_all:
        return PurchaseAction.ALL
    if any(key in visible for key in CURRENCIES):
        return PurchaseAction.BUY
    return PurchaseAction.WAIT


class GiftHandler(Handler):
    def start(self, s, run):
        if s.tick.match(locator('shop_gifts', '商店日常')):
            yield from press(s, 'shop_gifts', '商店日常')
        yield from s.sleep(1500)
        return self.claim

    def claim(self, s, run):
        available = bool(s.tick.match(locator('shop_gifts', '免费礼包')))
        if available:
            yield from press(s, 'shop_gifts', '免费礼包')
            yield from press(s, 'reward_dialog', '商店购买_获得奖励')
            yield from press(s, 'shop_gifts', '每日礼包')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='login gift processed', available=available)


@dataclass
class WeeklyShopRun(HandlerRun):
    page_index: int = 0
    product_index: int = 0
    products: list[dict] = field(default_factory=list)


class WeeklyShopHandler(Handler):
    run_type = WeeklyShopRun

    def __init__(self, settings, navigator, journal=None):
        super().__init__(settings, navigator)
        self.journal = journal or Journal('purchases')

    def start(self, s, run):
        if run.page_index == len(self.settings.pages):
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(reason='weekly products processed', products=run.products)
        page = self.settings.pages[run.page_index]
        target = Scene.MERIT_SHOP if page == '功勋商店' else Scene.WEEKLY_SHOP
        yield from navigate(s, self.navigator, target)
        if page != '功勋商店':
            yield from press(s, '每周商店', page)
            yield from s.sleep(1200)
        run.product_index = 0
        return self.process_product

    def process_product(self, s, run):
        page = self.settings.pages[run.page_index]
        products = PRODUCTS[page]
        product = products[run.product_index]
        found = bool(s.tick.match(locator('每周商店', product)))
        scroll_limit = 3 if page == '特殊' else 4 if page == '功勋商店' else 0
        for _ in range(scroll_limit):
            if found:
                break
            s.tick.swipe([(600, 560), (600, 180)], duration=650)
            yield CONTINUE
            yield from s.sleep(1000)
            found = bool(s.tick.match(locator('每周商店', product)))
        result = (yield from self.purchase(s, page, product)) if found else 'missing'
        run.products.append({'page': page, 'product': product, 'status': result})
        run.product_index += 1
        if run.product_index == len(products):
            run.page_index += 1
            return self.start
        return self.process_product

    def purchase(self, s, page, product):
        day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        identity = f'{day}/{page}/{product}'
        journal = self.journal.read()
        if identity in journal:
            return 'already recorded: ' + journal[identity]
        yield from press(s, '每周商店', product)
        # Currency icons also exist outside dialogs (native guild fixture proved
        # this). Product selection alone is not sufficient confirmation context.
        yield from s.wait(locator('shop_purchase_dialog', '全买'))
        started = now(s.tick)
        selected_all = False
        submitted = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            keys = CURRENCIES + ('全买', '获得奖励', '购买成功')
            visible = {key for key in keys if s.tick.match(locator('每周商店', key))}
            action = choose(visible, selected_all=selected_all, submitted=submitted)
            if action is PurchaseAction.ALL:
                selected_all = True
                yield from press(s, 'shop_purchase_dialog', '全买')
            elif action is PurchaseAction.BUY:
                currency = next(key for key in CURRENCIES if key in visible)
                # Crash after confirm must not replay a spend on daily resume.
                journal[identity] = 'intent: outcome unknown'
                self.journal.write(journal)
                submitted = True
                yield from press(s, '每周商店', currency)
            elif action is PurchaseAction.REWARD:
                key = '获得奖励' if '获得奖励' in visible else '购买成功'
                yield from press(s, '每周商店', key)
                journal[identity] = 'purchased'
                self.journal.write(journal)
                return 'purchased'
            else:
                yield CONTINUE
        raise TimeoutError(f'Purchase outcome unknown for {product}; journal prevents replay')
