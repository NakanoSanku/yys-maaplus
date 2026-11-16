"""Task-local policies, state and execution for shop."""
from enum import Enum, auto
from datetime import datetime, timezone, timedelta
from maaplus import CONTINUE
from yys.flows.common import Flow, Status, navigate, press
from yys.navigation import Scene
from yys.persistence import Journal
from yys.steps.common import now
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


class GiftFlow(Flow):
    def run(self, s):
        if s.tick.match(locator('shop_gifts', '商店日常')):
            yield from press(s, 'shop_gifts', '商店日常')
        yield from s.sleep(1500)
        available = bool(s.tick.match(locator('shop_gifts', '免费礼包')))
        if available:
            yield from press(s, 'shop_gifts', '免费礼包')
            yield from press(s, 'reward_dialog', '商店购买_获得奖励')
            yield from press(s, 'shop_gifts', '每日礼包')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.COMPLETED,
                    'login gift processed', available=available)


class WeeklyShopFlow(Flow):
    def __init__(self, settings, navigator, journal=None):
        super().__init__(settings, navigator)
        self.journal = journal or Journal('purchases')

    def run(self, s):
        results = []
        for page in self.settings.pages:
            target = Scene.MERIT_SHOP if page == '功勋商店' else Scene.WEEKLY_SHOP
            yield from navigate(s, self.navigator, target)
            if page != '功勋商店':
                yield from press(s, '每周商店', page)
                yield from s.sleep(1200)
            for product in PRODUCTS[page]:
                found = bool(s.tick.match(locator('每周商店', product)))
                scroll_limit = 3 if page == '特殊' else 4 if page == '功勋商店' else 0
                for _ in range(scroll_limit):
                    if found:
                        break
                    s.tick.swipe([(600, 560), (600, 180)], duration=650)
                    yield CONTINUE
                    yield from s.sleep(1000)
                    found = bool(s.tick.match(locator('每周商店', product)))
                if not found:
                    results.append({'page': page, 'product': product, 'status': 'missing'})
                    continue
                result = yield from self.purchase(s, page, product)
                results.append({'page': page, 'product': product, 'status': result})
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='weekly products processed', products=results)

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
