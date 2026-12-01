"""每周商店商品选择与购买记录。"""
from dataclasses import dataclass, field
from enum import Enum, auto
from datetime import datetime, timezone, timedelta
import re
from maaplus import CONTINUE
from yys.handlers.common import Handler, HandlerRun, Status, center, navigate, press
from yys.navigation import Scene, scene_is
from yys.persistence import Journal
from yys.shop_choices import ALL_SHOP_PRODUCTS, MERIT_TITLES, PRODUCT_TITLES, WEEKLY_SHOP_PRODUCTS as PRODUCTS  # noqa: F401 (re-export)
from yys.steps import now
from yys.ui import locator


class PurchaseAction(Enum):
    ALL = auto()
    BUY = auto()
    REWARD = auto()
    WAIT = auto()


CURRENCY_BY_PAGE = {'特殊': '金币购买', '勋章': '勋章购买', '友情页': '友情点购买', '功勋商店': '功勋购买'}
CURRENCIES = tuple(CURRENCY_BY_PAGE.values())
MERIT_ROWS = {'功勋礼包': 0, '经验手札·中': 1, '奉为达摩': 2, '随机六星御魂': 2,
              '神秘的符咒': 3, '御行碎片礼包': 3, '皮肤券': 4}


def purchase_day():
    return datetime.now(timezone(timedelta(hours=8))).date().isoformat()


def purchase_identity(day, page, product):
    return f'{day}/{page}/{product}'


def text_boxes(hit):
    if hit.texts:
        return zip(hit.texts, hit.boxes)
    return ((hit.text, hit.box),) if hit.text and hit.box else ()


def grocery_stock(labels, title):
    titles = [box for text, box in labels if text == title]
    if len(titles) != 1:
        return 'unconfirmed', None, None
    cx, cy = center(titles[0])
    remaining = []
    prices = []
    for text, box in labels:
        x, y = center(box)
        if abs(x - cx) <= 30 and 125 <= cy - y <= 175:
            if text == '售罄':
                remaining.append(0)
            elif match := re.fullmatch(r'剩余购买次数[:：]([0-9]+)', text):
                remaining.append(int(match[1]))
        if -10 <= x - cx <= 55 and 25 <= y - cy <= 55 and re.fullmatch(r'[0-9]+', text):
            prices.append(int(text))
    quantity = remaining[0] if len(remaining) == 1 else None
    price = prices[0] if len(prices) == 1 else None
    if quantity is None:
        return 'unconfirmed', None, price
    return 'sold_out' if quantity == 0 else 'available', quantity, price


def shelf_limit(tick, product_box):
    x, y, width, height = product_box
    cx, cy = x + width / 2, y + height / 2
    limits = []
    for label, (lx, ly, lw, lh) in text_boxes(tick.match(locator('weekly_shop', '剩余购买次数'))):
        # On this shelf the two rows of price cards are about 248 px apart.
        # A label must be directly above this card, even when products reorder.
        if lx <= cx <= lx + lw and 0 < cy - (ly + lh) <= 200:
            match = re.fullmatch(r'剩余购买次数\s*[:：]\s*([1-9][0-9]*)', label.strip())
            if match:
                limits.append(int(match[1]))
    return limits[0] if len(limits) == 1 else None


def grocery_observation(tick, product):
    if product == '御灵门票' and (sold := tick.match(locator('weekly_shop', '御灵门票售罄'))):
        return 'sold_out', tuple(sold.box)
    item = tick.match(locator('每周商店', product))
    return ('available', tuple(item.box)) if item else None


def wait_for_shelf_to_settle(s, observe):
    """Confirm stable shelf evidence across two captures before the scroll timeout."""
    yield CONTINUE
    deadline = now(s.tick) + 1000
    previous = None
    while now(s.tick) < deadline:
        current = observe(s.tick)
        if current is not None and current == previous:
            return current
        previous = current
        yield CONTINUE
    return None


def dialog_quantity(tick, all_button):
    _, y, _, height = all_button.box
    counts = []
    for text, (_, qy, _, qh) in text_boxes(tick.match(locator('shop_purchase_dialog', '购买数量'))):
        if qh <= height + 8 and y <= qy + qh / 2 <= y + height and re.fullmatch(r'[1-9][0-9]*', text):
            counts.append(int(text))
    return counts[0] if len(counts) == 1 else None


@dataclass
class MeritCard:
    box: tuple
    stock: int | None
    price: int | None
    locked: bool

    @property
    def confirmed(self):
        return self.locked or self.stock == 0 or (self.stock is not None and bool(self.price))


def shelf_labels(tick, group, marker):
    return [(''.join(text.split()), box) for text, box in
            text_boxes(tick.match(locator(group, marker)))]


def merit_labels(tick):
    return shelf_labels(tick, 'merit_shop', '商品名称')


def merit_card(labels, title):
    titles = [box for text, box in labels if text == title]
    if len(titles) != 1:
        return None
    cx, cy = center(titles[0])
    stocks, prices = [], []
    locked = False
    for text, box in labels:
        x, y = center(box)
        if abs(x - cx) > 85:  # Adjacent columns are 225 px apart.
            continue
        if 104 <= y - cy <= 148:
            if match := re.fullmatch(r'(?:本周)?剩余数量\s*([0-9]+)', text):
                stocks.append(int(match[1]))
            elif text in ('售罄', '已售罄'):
                stocks.append(0)
            elif re.fullmatch(r'[0-9]+级寮解锁', text):
                locked = True
        elif 150 <= y - cy <= 183 and re.fullmatch(r'[0-9]+', text) and box[3] >= 18:
            prices.append(int(text))
    return MeritCard(titles[0], stocks[0] if len(stocks) == 1 else None,
                     prices[0] if len(prices) == 1 else None, locked)


def merit_scroll_observation(tick, title, previous_edge, forward):
    if not tick.match(locator('merit_shop', '货架标题')):
        return None
    labels = merit_labels(tick)
    card = merit_card(labels, title)
    if card:
        if card.confirmed:
            return card, ()
        return None
    if previous_edge is None:
        return None
    positions = tuple((text, tuple(box)) for text, box in labels if text in MERIT_ROWS)
    edge = (max if forward else min)((MERIT_ROWS[text] for text, _ in positions), default=previous_edge)
    target = MERIT_ROWS[title]
    # A known row must enter in the scroll direction, with the target still further ahead.
    advanced = previous_edge < edge < target if forward else target < edge < previous_edge
    return (None, positions) if advanced else None


def merit_amount(tick, key):
    amounts = [int(text) for text, _ in text_boxes(tick.match(locator('merit_shop', key)))
               if re.fullmatch(r'[0-9]+', text)]
    return amounts[0] if len(amounts) == 1 else None


def choose(visible, *, selected_all=False, submitted=False):
    if submitted:
        if '获得奖励' in visible or '购买成功' in visible:
            return PurchaseAction.REWARD
        return PurchaseAction.WAIT
    if '全买' in visible and not selected_all:
        return PurchaseAction.ALL
    if any(key in visible for key in CURRENCIES):
        return PurchaseAction.BUY
    return PurchaseAction.WAIT


def purchase_summary(products):
    groups = {}
    for item in products:
        groups.setdefault(item['status'], []).append(item)
    parts = [f"本次购入 {len(groups.get('purchased', []))} 种"]
    if bought := groups.get('already recorded: purchased'):
        parts.append(f'已有购买记录 {len(bought)} 种')
    for status, label in (('sold_out', '售罄'), ('missing', '未找到'),
                          ('insufficient_funds', '余额不足'), ('locked', '未解锁'),
                          ('already recorded: intent: outcome unknown', '先前购买结果待核对')):
        if items := groups.get(status):
            pages = {}
            for item in items:
                product = item['product']
                title = MERIT_TITLES.get(product, PRODUCT_TITLES.get(product, product))
                pages.setdefault(item['page'], []).append(title)
            parts.append(f'{label} ' + '，'.join(f"{page}（{'、'.join(names)}）" for page, names in pages.items()))
    return '，'.join(parts)


@dataclass
class WeeklyShopRun(HandlerRun):
    page_index: int = 0
    product_index: int = 0
    products: list[dict] = field(default_factory=list)
    balances: dict[str, int] = field(default_factory=dict)


class WeeklyShopHandler(Handler):
    run_type = WeeklyShopRun

    def __init__(self, settings, navigator, journal=None):
        super().__init__(settings, navigator)
        self.journal = journal or Journal('purchases')

    def start(self, s, run):
        pages = self.settings.selected_pages
        if not pages and self.settings.products != (ALL_SHOP_PRODUCTS,):
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '所选货架没有勾选的商品', products=[])
        while run.page_index < len(pages):
            page = pages[run.page_index]
            journal = self.journal.read()
            day = purchase_day()
            recorded = [(product, journal.get(purchase_identity(day, page, product)))
                        for product in self.settings.products_for(page)]
            if all(status for _, status in recorded):
                run.products.extend({'page': page, 'product': product, 'status': 'already recorded: ' + status}
                                    for product, status in recorded)
                run.page_index += 1
                continue
            yield from self.open_shelf(s, page)
            run.product_index = 0
            return self.process_product
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason=purchase_summary(run.products), products=run.products)

    def open_shelf(self, s, page):
        target = Scene.MERIT_SHOP if page == '功勋商店' else Scene.WEEKLY_SHOP
        yield from navigate(s, self.navigator, target, self.settings.wait_timeout_ms)
        if page != '功勋商店':
            yield from self.select_category(s, page)

    def select_category(self, s, page):
        started = now(s.tick)
        tab_marker = locator('weekly_shop', '分类_' + page)
        selected_marker = locator('weekly_shop', '已选分类')
        retry_at = None
        scrolled = False
        previous = None
        while (current := now(s.tick)) - started <= self.settings.wait_timeout_ms:
            tab = s.tick.match(tab_marker)
            tab_box = tuple(tab.box) if tab else None
            selected_box = None
            if tab_box and (highlight := s.tick.match(selected_marker)):
                _, y, _, height = tab_box
                _, hy, _, hh = highlight.box
                if y < hy + hh and hy < y + height:
                    selected_box = tuple(highlight.box)
            observation = tab_box, selected_box
            if selected_box and (retry_at is None or observation == previous):
                return
            rail_settled = scrolled and tab_box is not None and observation == previous
            if not selected_box and (retry_at is None or current >= retry_at or rail_settled):
                scrolled = not tab
                if tab:
                    tab.click()
                else:
                    # The three supported categories fit together at the top of the rail.
                    s.tick.swipe([(1208, 165), (1208, 532)], duration=550)
                previous = None
                yield CONTINUE
                retry_at = now(s.tick) + 850
            else:
                previous = observation
                yield CONTINUE
        raise TimeoutError(f'未能确认杂货铺选中「{page}」分类')

    def process_product(self, s, run):
        page = self.settings.selected_pages[run.page_index]
        products = self.settings.products_for(page)
        product = products[run.product_index]
        identity = purchase_identity(purchase_day(), page, product)
        recorded = self.journal.read().get(identity)
        if recorded:
            result = 'already recorded: ' + recorded
        elif page == '功勋商店':
            result = yield from self.merit_product(s, product, identity)
        else:
            result = yield from self.grocery_product(s, page, product, identity)
        run.products.append({'page': page, 'product': product, 'status': result})
        run.product_index += 1
        if run.product_index == len(products):
            run.page_index += 1
            return self.start
        return self.process_product

    def grocery_product(self, s, page, product, identity):
        scroll_limit = 3 if page == '特殊' else 0
        target = grocery_observation(s.tick, product)
        for attempt in range(scroll_limit + 1):
            if target:
                status, box = target
                if status == 'sold_out':
                    return status
                limit = shelf_limit(s.tick, box)
                return (yield from self.purchase(s, page, product, identity, limit))
            if attempt == scroll_limit:
                break
            s.tick.swipe([(600, 560), (600, 180)], duration=650)
            target = yield from wait_for_shelf_to_settle(s, lambda tick: grocery_observation(tick, product))
            if target is None:
                target = grocery_observation(s.tick, product)
        return 'missing'

    def merit_product(self, s, product, identity):
        title = MERIT_TITLES[product]
        card = yield from self.find_merit_card(s, title)
        if card is None:
            return 'missing'
        if card.locked:
            return 'locked'
        if card.stock == 0:
            return 'sold_out'
        if not card.confirmed:
            raise RuntimeError(f'无法核对「{title}」的货架库存和单价')
        balance = merit_amount(s.tick, '余额')
        if balance is None:
            raise RuntimeError(f'无法核对「{title}」的功勋余额')
        limit = min(card.stock, balance // card.price)
        if not limit:
            return 'insufficient_funds'
        return (yield from self.purchase(s, '功勋商店', product, identity, limit, merit=card))

    def find_merit_card(self, s, title):
        card = None
        for attempt in range(5):
            distance = 370
            rows = []
            if card is None:
                if not s.tick.match(locator('merit_shop', '货架标题')):
                    raise RuntimeError(f'查找「{title}」时功勋货架不可见')
                labels = merit_labels(s.tick)
                card = merit_card(labels, title)
                rows = [MERIT_ROWS[text] for text, _ in labels if text in MERIT_ROWS]
                # A scroll may have left the previous product below the new target.
                if rows and min(rows) > MERIT_ROWS[title]:
                    distance = -370
            if card:
                # The bottom edge may clip the count or price while the title is fully visible.
                if card.confirmed or center(card.box)[1] < 421 or attempt == 4:
                    return card
                distance = 175
            if attempt < 4:
                forward = distance > 0
                start = 510 if forward else 175
                previous_edge = (max if forward else min)(rows, default=None)
                s.tick.swipe([(600, start), (600, start - distance)], duration=650)
                observation = yield from wait_for_shelf_to_settle(
                    s, lambda tick: merit_scroll_observation(tick, title, previous_edge, forward))
                card = observation[0] if observation else None
        return None

    def purchase(self, s, page, product, identity, limit, *, merit=None):
        journal = self.journal.read()
        if merit:
            s.tick.click_area(merit.box)
            yield CONTINUE
        else:
            yield from press(s, '每周商店', product)
        started = now(s.tick)
        selected_all = False
        needs_quantity = False
        quantity = None
        total = None
        all_pressed_at = None
        all_pressed_selection = None
        selection = None
        submitted = False
        currency = CURRENCY_BY_PAGE[page]
        title = MERIT_TITLES[product] if merit else PRODUCT_TITLES.get(product, product)
        currency_marker = locator('每周商店', currency)
        if merit:
            dialog_marker = locator('merit_shop', '弹窗后货架标题')
            title_marker = locator('merit_shop', '购买标题')
        else:
            dialog_marker = currency_marker
            title_marker = locator('shop_purchase_dialog', '商品标题')
        purchase_fields = {'page': page, 'product': product, 'currency': currency}
        while (current := now(s.tick)) - started <= self.settings.wait_timeout_ms:
            previous_selection, selection = selection, None
            if submitted:
                visible = {key for key in ('获得奖励', '购买成功') if s.tick.match(locator('每周商店', key))}
            else:
                if not s.tick.match(dialog_marker):
                    yield CONTINUE
                    continue
                item = s.tick.match(title_marker)
                actual = ''.join((item.text or '').split())
                if merit and actual and actual != title:
                    raise RuntimeError(f'要购买「{title}」，功勋弹窗显示「{actual}」')
                if not item or actual != title or (merit and not s.tick.match(currency_marker)):
                    yield CONTINUE
                    continue
                all_button = s.tick.match(locator('shop_purchase_dialog', '全买'))
                visible = {currency, '全买'} if all_button else {currency}
                needs_quantity |= bool(all_button) or (limit is not None and limit > 1)
                if needs_quantity:
                    if limit is None:
                        raise RuntimeError(f'无法核对「{title}」的货架剩余购买次数')
                    if not all_button:
                        yield CONTINUE
                        continue
                    quantity = dialog_quantity(s.tick, all_button)
                    selected_all = quantity == limit
                    if quantity is not None:
                        selection = quantity, all_button.box
                    if not selected_all and all_pressed_at is not None:
                        # Retry the idempotent max selection early after two fresh, unchanged readings.
                        unchanged = selection is not None and selection == previous_selection == all_pressed_selection
                        if current - all_pressed_at < (600 if unchanged else 1200):
                            yield CONTINUE
                            continue
                if merit:
                    total = merit_amount(s.tick, '付款总价')
                    if total != merit.price * (quantity or 1):
                        yield CONTINUE
                        continue
                    purchase_fields['total_price'] = total
            action = choose(visible, selected_all=selected_all, submitted=submitted)
            if action is PurchaseAction.ALL:
                all_pressed_at = now(s.tick)
                all_pressed_selection, selection = selection, None
                yield from press(s, 'shop_purchase_dialog', '全买')
            elif action is PurchaseAction.BUY:
                # Crash after confirm must not replay a spend on daily resume.
                journal[identity] = 'intent: outcome unknown'
                self.journal.write(journal)
                if quantity is not None:
                    purchase_fields['quantity'] = quantity
                elif limit == 1:
                    purchase_fields['quantity'] = 1
                summary = title
                if 'quantity' in purchase_fields:
                    summary += f" ×{purchase_fields['quantity']}"
                if 'total_price' in purchase_fields:
                    summary += f"，合计 {purchase_fields['total_price']} {currency.removesuffix('购买')}"
                self.explain(s, f'购买待确认 · {summary}', **purchase_fields)
                submitted = True
                started = now(s.tick)
                yield from press(s, '每周商店', currency)
            elif action is PurchaseAction.REWARD:
                journal[identity] = 'purchased'
                self.journal.write(journal)
                self.explain(s, f'购买已确认 · {title}', **purchase_fields)
                yield from self.return_to_shelf(s, page, visible)
                return 'purchased'
            else:
                yield CONTINUE
        if submitted:
            raise TimeoutError(f'Purchase outcome unknown for {product}; journal prevents replay')
        if needs_quantity and not selected_all:
            raise TimeoutError(f'「{title}」全买数量未确认，货架剩余 {limit}，弹窗读数 {quantity}')
        if merit and total != merit.price * (quantity or 1) and total is not None:
            raise TimeoutError(f'「{title}」功勋总价未确认，单价 {merit.price}，数量 {quantity}，弹窗总价 {total}')
        raise TimeoutError(f'Purchase dialog did not confirm {title} / {currency}')

    def return_to_shelf(self, s, page, visible):
        # Six-star souls have a full-screen detail receipt. Remaining products
        # are invisible until it closes and the shelf has rearranged itself.
        started = now(s.tick)
        retry_dismiss_at = started
        shelf_seen = False
        scene = Scene.MERIT_SHOP if page == '功勋商店' else Scene.WEEKLY_SHOP
        while (current := now(s.tick)) - started <= self.settings.wait_timeout_ms:
            key = next((key for key in ('获得奖励', '购买成功') if key in visible), None)
            shelf = key is None and scene_is(self.navigator, scene, s.tick)
            if shelf and shelf_seen:
                return
            shelf_seen = shelf
            if key and current >= retry_dismiss_at:
                yield from press(s, '每周商店', key)
                # Keep the retry cooldown, while checking for a settled shelf on each frame.
                retry_dismiss_at = now(s.tick) + 800
            else:
                yield CONTINUE
            visible = {key for key in ('获得奖励', '购买成功') if s.tick.match(locator('每周商店', key))}
        raise TimeoutError('购买已确认，但未能返回商品货架')
