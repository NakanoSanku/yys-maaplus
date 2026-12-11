"""扩展商店按货架、货币、折扣和弹窗金额逐项核对。"""
import re

from maaplus import CONTINUE

from ..shop_choices import PRODUCT_TITLES, SPECIALTY_CURRENCY
from ..steps import aligned_text_rows, boxes, ocr_rows, stable_reading, unique_text_row
from ..telemetry import parse_amount
from ..ui import locator
from ..ui.screens.shop.specialty_shop import SpecialtyShopUI as UI, page_open, soul_shelf_open


_SOUL_SET_AND_SLOT = re.compile(r'(.+?)[·・. ]?[壹贰貳叁參肆伍陆陸]')


def _soul_set(label):
    match = _SOUL_SET_AND_SLOT.fullmatch(label.strip())
    return match[1] if match else None


def soul_shelf_prices(tick):
    if not soul_shelf_open(tick):
        return ()
    coins = boxes(tick.match(UI.秘魂屋标价金币))
    prices = []
    for marker in (UI.秘魂屋上排价格, UI.秘魂屋下排价格):
        for text, box in ocr_rows(tick.match(marker)):
            x, y, _, height = box
            adjacent = [(cx, cy) for cx, cy, width, ch in coins if 0 <= x - cx - width <= 24
                        and abs(y + height / 2 - cy - ch / 2) <= 12]
            if len(adjacent) == 1 and text.isascii() and text.isdecimal() and int(text) > 0:
                prices.append((int(text), tuple(box)))
    return tuple(prices)


def soul_refresh_quote(tick):
    if soul_shelf_open(tick) and tick.match(UI.秘魂屋刷新勾玉):
        text = tick.match(UI.秘魂屋刷新费用).text or ''
        match = re.fullmatch(r'([0-9]{1,8})\s*[/／]\s*([0-9]{1,4})', text)
        if match:
            return '勾玉', int(match[1]), int(match[2])
    return None


def _soul_price_for(prices, name_box):
    x, y, width, height = name_box
    amounts = [price for price, (px, py, pw, ph) in prices
               if abs(px + pw / 2 - x - width / 2) <= 80 and 20 <= py + ph / 2 - y - height / 2 <= 56]
    return ('金币', amounts[0]) if len(amounts) == 1 else None


def _soul_wallet(tick):
    if tick.match(UI.秘魂屋顶栏金币):
        amount = parse_amount('金币', tick.match(UI.秘魂屋顶栏金币数值).text)
        if amount is not None:
            # An abbreviated balance only establishes the amount below its rounding step.
            return '金币', max(0, amount[0] - amount[1] + 1)
    return None


def card_labels(rows, anchor, *, half_width=95, height=151):
    x, y, w, h = anchor
    cx = x + w / 2
    return tuple((text.strip(), box) for text, box in rows
                 if abs(box[0] + box[2] / 2 - cx) <= half_width
                 and y - 9 <= box[1] + box[3] / 2 <= y + h + height)


def money(rows, allowed):
    """Read exactly one adjacent amount and currency, including two separate OCR boxes."""
    found = []
    for text, box in rows:
        compact = re.sub(r'[\s,，]', '', text)
        for currency in allowed:
            label = re.escape(currency)
            for pattern in (rf'(?:余额|拥有|价格|总价|售价|消耗)?[：:]?(\d+){label}',
                            rf'{label}(?:余额|价格|总价)?[：:]?(\d+)'):
                if match := re.fullmatch(pattern, compact):
                    found.append((currency, int(match[1])))
            if compact == currency:
                x, y, w, h = box
                for value, numbox in rows:
                    digits = re.sub(r'[,，\s]', '', value)
                    if (digits.isascii() and digits.isdigit() and -2 <= numbox[0] - x - w <= 30
                            and abs(numbox[1] + numbox[3] / 2 - y - h / 2) <= max(10, h / 2)):
                        found.append((currency, int(digits)))
    return found[0] if len(found) == 1 else None


def read_discount(rows):
    values = set()
    for text, _ in rows:
        match = re.fullmatch(r'(\d{1,2})(?:\.(\d))?\s*折', text)
        if match:
            values.add(int(match[1]) * 10 + int(match[2] or 0))
        elif match := re.fullmatch(r'(?:原价的)?(\d{1,3})%', text):
            values.add(int(match[1]))
    return next(iter(values)) if len(values) == 1 else None


def shelf_card(tick, page, product, max_discount, allow_jade):
    if not page_open(tick, page):
        return None
    rows = ocr_rows(tick.match(UI.商品清单))
    if not rows:
        return None
    title = PRODUCT_TITLES.get(product, product)
    current_soul_shelf = page == '秘魂屋' and soul_shelf_open(tick)
    matches = [box for text, box in rows if (_soul_set(text) if current_soul_shelf else text) == title]
    if not matches:
        return 'missing', (), '', 0
    soul_prices = soul_shelf_prices(tick) if current_soul_shelf else ()
    # For duplicate souls take only an unambiguously verified eligible offer.
    rejected = 'unverified'
    offers = []
    for box in matches:
        card = card_labels(rows, box)
        labels = {text for text, _ in card}
        if labels & {'售罄', '已售罄', '已购买'}:
            rejected = 'sold_out'
            continue
        if page in ('秘魂屋', '神秘商店'):
            discount = read_discount(card)
            if (discount is None and max_discount < 100) or (discount is not None and discount > max_discount):
                rejected = 'discount_filtered'
                continue
        amount = _soul_price_for(soul_prices, box) if current_soul_shelf else money(card, SPECIALTY_CURRENCY[page])
        if not amount or amount[1] <= 0:
            continue
        currency, price = amount
        if currency == '勾玉' and not allow_jade:
            rejected = 'currency_disabled'
            continue
        balance = _soul_wallet(tick) if current_soul_shelf else money(ocr_rows(tick.match(UI.钱包)), (currency,))
        if not balance:
            continue
        if balance[1] < price:
            rejected = 'insufficient_funds'
            continue
        offers.append((price, tuple(box), currency))
    if offers:
        price, box, currency = min(offers)
        return 'available', box, currency, price
    return rejected, (), '', 0


def confirm_one(tick, title, currency, price):
    rows = ocr_rows(tick.match(UI.交易详情))
    currencies = ('金币', '勾玉', '魂玉', '荣誉', '魅力', '勋章', '功勋', '友情点')
    if not unique_text_row(rows, title) or money(rows, currencies) != (currency, price):
        return None
    quantity = [int(m[1]) for text, _ in rows if (m := re.fullmatch(r'(?:数量|购买数量|×|x)\s*[：:×x]?\s*(\d+)', text))]
    if not quantity:
        for label, anchor in rows:
            if label.rstrip('：:') in ('数量', '购买数量'):
                line = aligned_text_rows(rows, anchor)
                quantity.extend(int(text) for text, box in line if text.isdecimal() and box[0] > anchor[0])
    if not quantity:
        quantity = [int(text) for text, _ in ocr_rows(tick.match(locator('shop_purchase_dialog', '购买数量'))) if text.isdecimal()]
    if quantity != [1]:
        return None
    buttons = [box for text, box in rows if text in ('购买', '确认购买', '兑换', '确认兑换')]
    return tuple(buttons[0]) if len(buttons) == 1 else None


def buy_one(s, handler, page, product, identity):
    cfg = handler.settings
    state = yield from stable_reading(s, lambda tick: shelf_card(tick, page, product, cfg.max_discount_percent,
                                     cfg.mystery_allow_jade), cfg.wait_timeout_ms)
    if state is None:
        raise TimeoutError(f'「{page}」商品列表未稳定')
    status, box, currency, price = state
    if status != 'available':
        return status
    title = PRODUCT_TITLES.get(product, product)
    if page == '秘魂屋' and soul_shelf_open(s.tick):
        labels = [label for label, area in ocr_rows(s.tick.match(UI.商品清单))
                  if tuple(area) == box and _soul_set(label) == title]
        if len(labels) != 1:
            raise RuntimeError(f'「{title}」的货架号位已变化')
        title = labels[0]
    s.tick.click_area(box)
    yield CONTINUE
    button = yield from stable_reading(s, lambda tick: confirm_one(tick, title, currency, price), cfg.wait_timeout_ms)
    if not button:
        raise RuntimeError(f'「{title}」的商品名、货币、单价或数量未通过复核')
    journal = handler.journal.read()
    journal[identity] = 'intent: outcome unknown'
    handler.journal.write(journal)
    s.tick.click_area(button)
    yield CONTINUE
    def received(tick):
        for marker in ('获得奖励', '购买成功'):
            match = tick.match(locator('每周商店', marker))
            if match and match.box:
                return marker, tuple(match.box)
    receipt = yield from stable_reading(s, received, cfg.wait_timeout_ms)
    if not receipt:
        raise TimeoutError(f'「{title}」购买结果未知，已记录提交以免重复')
    journal[identity] = 'purchased'
    handler.journal.write(journal)
    fields = {'page': page, 'product': product, 'currency': currency + '购买', 'quantity': 1,
              'total_price': price, 'status': 'purchased'}
    handler.last_run.receipts.append(fields)
    handler.explain(s, f'购买已确认 · {title} ×1', **fields)
    s.tick.click_area(receipt[1])
    yield CONTINUE
    if not (yield from stable_reading(s, lambda t: True if page_open(t, page) else None, cfg.wait_timeout_ms)):
        raise TimeoutError(f'已购买「{title}」，未回到「{page}」')
    return 'purchased'


def free_refresh(s, handler, page, day):
    from datetime import date
    if page != '神秘商店' or not handler.settings.free_refresh or date.fromisoformat(day).weekday() not in (2, 5):
        return False
    identity = f'{day}/{page}/免费刷新'
    journal = handler.journal.read()
    if identity in journal:
        return False
    def refresh_status(tick):
        quote = soul_refresh_quote(tick)
        if quote and quote[2] > 0:
            return ()
        if page_open(tick, page):
            hit = tick.match(UI.免费刷新)
            labels = ocr_rows(tick.match(UI.商品清单))
            if labels:
                return tuple(hit.box) if hit and hit.box else ()
    button = yield from stable_reading(s, refresh_status, handler.settings.wait_timeout_ms)
    if not button:
        return False
    before = ocr_rows(s.tick.match(UI.商品清单))
    journal[identity] = 'intent: outcome unknown'
    handler.journal.write(journal)
    s.tick.click_area(button)
    yield CONTINUE
    def refreshed(tick):
        cards = ocr_rows(tick.match(UI.商品清单))
        if page_open(tick, page) and (tick.match(UI.刷新回执) or (cards and cards != before and not tick.match(UI.免费刷新))):
            return 'refreshed', ()
        rows = ocr_rows(tick.match(UI.交易详情))
        words = {text for text, _ in rows}
        if (words & {'本次免费', '本次刷新免费', '免费刷新'} and
                not any(re.search(r'勾玉|魂玉|金币|充值|[¥￥]', text) for text in words)):
            box = unique_text_row(rows, '确认免费刷新') or unique_text_row(rows, '确认刷新')
            if box:
                return 'confirm', tuple(box)
    state = yield from stable_reading(s, refreshed, handler.settings.wait_timeout_ms)
    if state and state[0] == 'confirm':
        s.tick.click_area(state[1])
        yield CONTINUE
        state = yield from stable_reading(s, lambda t: True if refreshed(t) == ('refreshed', ()) else None,
                                          handler.settings.wait_timeout_ms)
    if not state:
        raise TimeoutError(f'「{page}」免费刷新结果未知，已保留本日记录')
    journal[identity] = 'refreshed'
    handler.journal.write(journal)
    return True
