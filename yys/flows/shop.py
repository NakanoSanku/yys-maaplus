"""Shop work is read-only by default, including the source's login gift."""
from datetime import datetime, timezone, timedelta
from maaplus import CONTINUE
from .common import Flow, Status, navigate, press
from ..decisions.shop import CURRENCIES, PRODUCTS, PurchaseAction, choose
from ..navigation import Scene
from ..persistence import Journal
from ..routes.daily import area
from ..steps.common import now
from ..ui import locator


class GiftFlow(Flow):
    def run(self, s):
        if s.tick.match(locator('商店购买', '商店日常')):
            yield from press(s, '商店购买', '商店日常')
        yield from s.sleep(1500)
        available = bool(s.tick.match(locator('商店购买', '免费礼包')))
        if available and not self.settings.read_only:
            yield from press(s, '商店购买', '免费礼包')
            yield from press(s, '商店购买', '获得奖励')
            yield from press(s, '商店购买', '每日礼包')
        # Source's 免费礼包 click claims immediately; there is no harmless purchase
        # dialog in this source flow. Read-only must stop BEFORE this click.
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.READ_ONLY if self.settings.read_only else Status.COMPLETED,
                    'login gift inspected', available=available)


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
                if self.settings.read_only:
                    # One inspected dialog is enough; no all-quantity or purchase input.
                    yield from navigate(s, self.navigator, Scene.COURTYARD)
                    self.finish(Status.READ_ONLY, 'purchase dialog cancelled', products=results)
                    return
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='weekly products processed', products=results)

    def purchase(self, s, page, product):
        day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        identity = f'{day}/{page}/{product}'
        journal = self.journal.read()
        if not self.settings.read_only and identity in journal:
            return 'already recorded: ' + journal[identity]
        yield from press(s, '每周商店', product)
        # Currency icons also exist outside dialogs (native guild fixture proved
        # this). Product selection alone is not sufficient confirmation context.
        yield from s.wait(locator('每周商店', '全买'))
        started = now(s.tick)
        selected_all = False
        submitted = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            keys = CURRENCIES + ('全买', '获得奖励', '购买成功')
            visible = {key for key in keys if s.tick.match(locator('每周商店', key))}
            action = choose(visible, read_only=self.settings.read_only, selected_all=selected_all, submitted=submitted)
            if action is PurchaseAction.CANCEL:
                area(s.tick, '每周商店', '购买弹窗关闭区域')
                yield CONTINUE
                yield from s.wait_gone(locator('每周商店', '全买'))
                return 'read_only'
            if action is PurchaseAction.ALL:
                selected_all = True
                yield from press(s, '每周商店', '全买')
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
