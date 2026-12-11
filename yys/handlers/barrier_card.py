"""Place the highest-star card in the selected inventory category with public fostering."""
from dataclasses import dataclass, field, replace
from operator import eq
import re
import time

from maaplus import CONTINUE, point
from .common import Handler, HandlerRun, Status, navigate
from ..decisions import steady_box
from ..navigation import Scene
from ..persistence import Journal
from ..settings import BARRIER_CARD_TYPES
from ..steps import boxes, InputGate, now, ocr_rows, require_transition, stable_reading, wait_for
from ..ui import click, locator
from ..ui.skin_calibration import calibrated_label_box


CARDS = 'barrier_cards'
ACCESS_LABELS = {'friends': ('仅好友', '仅好友寄养', '好友寄养'), 'invite_only': ('仅邀请', '仅受邀好友', '邀请寄养')}


def access_option(tick, visibility):
    rows = ocr_rows(tick.match(locator(CARDS, '权限')))
    labels = ACCESS_LABELS[visibility]
    choices = []
    for text, box in rows:
        text = re.sub(r'\s+', '', text)
        if text.removeprefix('结界寄养：').removeprefix('结界寄养:') in labels:
            choices.append((text, box))
    if len(choices) != 1:
        return None, False
    text, box = choices[0]
    x, y, _, h = box
    selected = text.startswith('结界寄养') or any(
        0 <= x - (cx + cw / 2) <= 85 and abs(y + h / 2 - (cy + ch / 2)) <= 24
        for cx, cy, cw, ch in boxes(tick.match(locator(CARDS, '选中'))))
    return box, selected
HOURLY_BONUSES = {
    '太鼓': ('勾玉', 'jade_per_hour'),
    '斗鱼': ('体力', 'stamina_per_hour'),
    '伞室内': ('金币', 'gold_per_hour'),
    '特殊变异': ('随机奖励', 'random_rewards_per_hour'),
}
RATE_SUFFIX = r'[+＋]([1-9]\d{0,5})[/／]h'
# With over 400 px of thumb travel and at most one row per card, this
# leaves more than a pixel of movement for a complete row at 1280x720.
MAX_STOCK_FOR_TOP_MARKER = 300


def seen(tick, screen, key):
    return bool(tick.match(locator(screen, key)))


def read_text(tick, screen, key):
    hit = tick.match(locator(screen, key))
    return re.sub(r'\s+', '', hit.text or '') if hit else ''


def read_number(tick, screen, key, pattern):
    match = re.fullmatch(pattern, read_text(tick, screen, key), re.IGNORECASE)
    return int(match.group(1)) if match else None


@dataclass(frozen=True)
class BarrierCard:
    card_type: str
    name: str
    hours: int | None
    experience_per_hour: int
    bonus_per_hour: int | None = None

    def describe(self):
        resource = HOURLY_BONUSES[self.card_type][0] if self.bonus_per_hour else '式神经验'
        amount = self.bonus_per_hour or self.experience_per_hour
        return f'{self.name} {self.hours} 小时，{resource} +{amount}/小时'

    def details(self):
        result = {'card_type': self.card_type, 'card_name': self.name, 'hours': self.hours,
                  'experience_per_hour': self.experience_per_hour}
        if self.bonus_per_hour:
            result[HOURLY_BONUSES[self.card_type][1]] = self.bonus_per_hour
        return result


@dataclass(frozen=True)
class InventoryReading:
    quantity: int | None
    control: str
    positions: tuple
    first_row: tuple | None = None


def read_card(tick, slot, card_type, *, running=False):
    if card_type == '太鼓':
        name = '太鼓' if seen(tick, CARDS, slot + '太鼓') else ''
    else:
        name = read_text(tick, CARDS, slot + '名称')
    if card_type == '特殊变异':
        if not name or name in BARRIER_CARD_TYPES:
            return None
    elif name != card_type:
        return None
    batch = getattr(getattr(tick, 'runtime', None), 'cache_ocr_fields', None)
    if batch is not None:
        fields = [] if running else ['时长']
        fields.append('经验')
        if card_type in HOURLY_BONUSES:
            fields.append('收益')
        batch(tick.image, tuple(locator(CARDS, slot + field) for field in fields))
    hours = None if running else read_number(tick, CARDS, slot + '时长', r'([1-9]\d?)小时')
    if not running and hours is None:
        return None
    experience = read_number(tick, CARDS, slot + '经验', '式神经验' + RATE_SUFFIX)
    if experience is None:
        return None
    bonus = None
    if card_type in HOURLY_BONUSES:
        bonus = read_number(tick, CARDS, slot + '收益', HOURLY_BONUSES[card_type][0] + RATE_SUFFIX)
        if bonus is None:
            return None
    return BarrierCard(card_type, name, hours, experience, bonus)


def is_public(tick):
    return seen(tick, CARDS, '默认公开') or (
        seen(tick, CARDS, '公开选项') and seen(tick, CARDS, '公开已选'))


def parse_card_countdown(text):
    """Seconds until the card expires, rounded up for the timer's displayed precision."""
    value = re.sub(r'\s+', '', text).replace('：', ':')
    value = re.sub(r'^剩余时间:?', '', value)
    match = re.fullmatch(r'(\d{1,2}):([0-5]\d):([0-5]\d)', value)
    if match:
        hours, minutes, seconds = map(int, match.groups())
        remaining = hours * 3600 + minutes * 60 + seconds
        return remaining + 1 if remaining else 0
    match = re.fullmatch(r'(?:(\d{1,2})小时)?(\d{1,2})分(?:钟)?(?:(\d{1,2})秒)?', value)
    if not match or (match[1] is None and match[3] is None):
        return None
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    if minutes >= 60 or seconds >= 60:
        return None
    remaining = hours * 3600 + minutes * 60 + seconds
    if match[3] is None:
        return remaining + 60
    return remaining + 1 if remaining else 0


def countdown_reading(hit):
    readings = [(seconds, text) for text in (hit.texts or (hit.text or '',))
                if (seconds := parse_card_countdown(text)) is not None]
    if readings and all(seconds == readings[0][0] for seconds, _ in readings):
        return readings[0]
    return None


def card_slot(tick):
    if not seen(tick, CARDS, '配置选中'):
        return None
    if seen(tick, CARDS, '空卡槽'):
        return 'empty'
    if seen(tick, CARDS, '可激活'):
        return 'preview'
    timer = tick.match(locator(CARDS, '运行中'))
    if timer:
        reading = countdown_reading(timer)
        return 'expired' if reading is not None and reading[0] == 0 else 'active'
    return None


def first_inventory_row(tick, card_type, key):
    if (not seen(tick, CARDS, '已筛' + card_type) or not seen(tick, CARDS, '星级降序')
            or seen(tick, CARDS, '卡种菜单')):
        return None
    card = read_card(tick, '首项', card_type)
    return (card, boxes(tick.match(locator(CARDS, key)))) if card else None


def same_inventory_row(previous, current):
    return previous[0] == current[0] and steady_box(previous[1], current[1]) is not None


def wait_stable(s, read, label, timeout=5_000, *, agrees=eq, bridge_misses=False):
    """Wait for two agreeing reads; bridge_misses compares with the last hit across misses."""
    started = now(s.tick)
    previous = None
    while now(s.tick) - started <= timeout:
        value = read(s.tick)
        if value is not None and previous is not None and agrees(previous, value):
            return value
        if value is not None or not bridge_misses:
            previous = value
        yield CONTINUE
    raise TimeoutError(f'未能稳定识别{label}')


@dataclass
class BarrierCardRun(HandlerRun):
    card: BarrierCard | None = None
    card_stock: dict[str, int | None] = field(default_factory=dict)


def collect_box(s, navigator, entry, title, claim):
    if not seen(s.tick, 'barrier', entry):
        return False
    yield from require_transition(s, 'barrier', entry, lambda tick: seen(tick, 'stamina_box', title))
    collected = False
    if seen(s.tick, 'stamina_box', claim):
        if not click(s.tick, 'stamina_box', claim):
            raise RuntimeError(f'{entry}领取点击未受理')
        yield CONTINUE
        def collected_state(tick):
            if not seen(tick, 'stamina_box', claim):
                if seen(tick, 'stamina_box', title):
                    return 'empty'
                if navigator.detect(tick) is Scene.BARRIER:
                    return 'barrier'
        if not (yield from stable_reading(s, collected_state, 4000)):
            raise TimeoutError(f'{entry}取出后未确认，停止重复领取')
        collected = True
    if seen(s.tick, 'stamina_box', title):
        yield from require_transition(s, 'stamina_box', '关闭', lambda tick: navigator.detect(tick) is Scene.BARRIER)
    return collected


class BarrierCardHandler(Handler):
    run_type = BarrierCardRun

    def __init__(self, settings, navigator, journal=None, clock=time.time):
        super().__init__(settings, navigator)
        self.journal = journal or Journal('barrier_card')
        self.clock = clock

    def start(self, s, run):
        if self.settings.collect_stamina or self.settings.collect_experience:
            yield from navigate(s, self.navigator, Scene.BARRIER, timeout=self.settings.wait_timeout_ms)
            for enabled, entry, title, claim in (
                (self.settings.collect_stamina, '体力盒', '食盒标题', '体力盒领取'),
                (self.settings.collect_experience, '经验酒壶', '酒壶标题', '酒壶领取'),
            ):
                if enabled:
                    yield from collect_box(s, self.navigator, entry, title, claim)
            yield from navigate(s, self.navigator, Scene.BARRIER_CARDS, timeout=self.settings.wait_timeout_ms)
        state = yield from wait_stable(s, card_slot, '结界卡状态')
        pending = self.journal.read().get('state') == 'pending'
        if state == 'active':
            if pending:
                self.journal.write({'state': 'active'})
            details = yield from self.read_countdown(s)
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout=self.settings.wait_timeout_ms)
            return self.finish(Status.SKIPPED, '已经有生效的结界卡', **details)
        if pending:
            raise RuntimeError('上次结界卡激活结果待核对，请检查自己的结界卡')
        if state == 'expired':
            return self.claim_expired_reward
        if state == 'preview':
            yield from navigate(s, self.navigator, Scene.BARRIER, timeout=self.settings.wait_timeout_ms)
            yield from navigate(s, self.navigator, Scene.BARRIER_CARDS, timeout=self.settings.wait_timeout_ms)
            if (yield from wait_stable(s, card_slot, '空结界卡槽')) != 'empty':
                raise RuntimeError('重新打开结界后卡槽仍未空出')
        return self.choose_card

    def claim_expired_reward(self, s, run):
        yield from navigate(s, self.navigator, Scene.BARRIER, timeout=self.settings.wait_timeout_ms)

        def reward(tick):
            if self.navigator.detect(tick) is not Scene.BARRIER or not (
                    seen(tick, 'barrier', '结界卡入口') or seen(tick, 'barrier', '结界卡文字')
                    or calibrated_label_box(tick, '结界卡')):
                return None
            return tick.match(locator('barrier', '结界卡奖励')) or None

        # The reward ring's gold highlight cycles, so live reads alternate hit/miss
        # (2026-12-06 05:37: 0.47, 0.92, 0.89, 0.92); agree across the misses.
        hit = yield from wait_stable(s, reward, '到期结界卡奖励入口', timeout=8_000, bridge_misses=True,
                                     agrees=lambda previous, current: steady_box(boxes(previous), boxes(current)) is not None)
        if not hit.click(resolver=point.center):
            raise RuntimeError('未能点击到期结界卡奖励')
        yield CONTINUE
        yield from navigate(s, self.navigator, Scene.BARRIER_CARDS, timeout=self.settings.wait_timeout_ms)
        yield from wait_stable(s, lambda tick: True if card_slot(tick) == 'empty' else None,
                               '领取后的空结界卡槽', timeout=8_000)
        self.journal.write({'state': 'empty'})
        self.explain(s, '已领取上一张结界卡奖励，卡槽已清空')
        return self.choose_card

    def choose_card(self, s, run):
        filter_stable = seen(s.tick, CARDS, '打开卡种')
        for card_type in self.settings.card_types:
            first_item = '首项太鼓' if card_type == '太鼓' else '首项名称'
            choice, filter_stable, quantity = yield from self.find_card(s, card_type, first_item,
                                                                        filter_stable=filter_stable)
            run.card_stock[card_type] = quantity
            if choice is None:
                continue
            run.card = choice
            return self.preview_card

        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout=self.settings.wait_timeout_ms)
        missing = list(run.card_stock)
        return self.finish(Status.SKIPPED, f'所选卡种均无库存（{"、".join(missing)}）',
                           missing_card_types=missing, card_stock=run.card_stock)

    def find_card(self, s, card_type, first_item, *, filter_stable=False):
        filter_selected = '已筛' + card_type
        if seen(s.tick, CARDS, '卡种菜单') or not seen(s.tick, CARDS, filter_selected):
            yield from require_transition(s, CARDS, '打开卡种', lambda tick: seen(tick, CARDS, '卡种菜单'),
                                          timeout=4_000, first_target_stable=filter_stable)
            option = '选' + card_type
            yield from require_transition(s, CARDS, option, lambda tick: (
                not seen(tick, CARDS, '卡种菜单') and seen(tick, CARDS, filter_selected)),
                timeout=4_000, first_target_stable=seen(s.tick, CARDS, option))

        def first(tick):
            return first_inventory_row(tick, card_type, first_item)

        def inventory(tick):
            if not seen(tick, CARDS, filter_selected) or seen(tick, CARDS, '卡种菜单'):
                return None
            quantity = read_number(tick, CARDS, '库存数量', r'(\d{1,5})/10000')
            empty = quantity == 0 and not seen(tick, CARDS, '首项时长')
            if not quantity and not empty:
                if not read_card(tick, '首项', card_type):
                    return None
                quantity = None
            if empty:
                arrow = tick.match(locator(CARDS, '打开卡种'))
                return InventoryReading(quantity, '打开卡种', boxes(arrow))
            descending = tick.match(locator(CARDS, '星级降序'))
            if descending:
                # A thumb at the upper stop and a full row at the top both
                # have to be visible before reusing an existing descending sort.
                top = (quantity is not None and 0 < quantity <= MAX_STOCK_FOR_TOP_MARKER
                       and seen(tick, CARDS, '库存滑块到顶') and seen(tick, CARDS, '库存首行对齐'))
                return InventoryReading(quantity, '星级降序', boxes(descending), first(tick) if top else None)
            ascending = tick.match(locator(CARDS, '星级升序'))
            return InventoryReading(quantity, '星级升序', boxes(ascending)) if ascending else None

        control_stable = False
        confirmed_first = None
        confirmed_quantity = None

        def stock_agrees(previous, current):
            nonlocal control_stable, confirmed_first, confirmed_quantity
            if previous.control != current.control or (previous.quantity == 0) != (current.quantity == 0):
                return False
            if previous.quantity == current.quantity and (current.quantity or 0) <= 10_000:
                confirmed_quantity = current.quantity
            # The next control can be checked on the two frames that confirm stock.
            control_stable = steady_box(previous.positions, current.positions) is not None
            if previous.first_row and current.first_row and same_inventory_row(previous.first_row, current.first_row):
                confirmed_first = current.first_row[0]
            return True

        stock = yield from wait_stable(s, inventory, f'{card_type}库存', agrees=stock_agrees)
        if stock.quantity == 0:
            return None, control_stable, 0
        if confirmed_first:
            return confirmed_first, False, confirmed_quantity
        order = stock.control
        if order == '星级降序':
            # Reset a list that might already be scrolled before selecting its first entry.
            yield from require_transition(s, CARDS, '星级降序', lambda tick: seen(tick, CARDS, '星级升序'),
                                          timeout=4_000, first_target_stable=control_stable)
            control_stable = True  # The current frame just confirmed the ascending control.
        yield from require_transition(s, CARDS, '星级升序', lambda tick: seen(tick, CARDS, '星级降序'),
                                      timeout=4_000, first_target_stable=control_stable)

        card, _ = yield from wait_stable(s, first, f'{card_type}库存首项', agrees=same_inventory_row)
        return card, False, confirmed_quantity

    def preview_card(self, s, run):
        choice = run.card
        first_item = '首项太鼓' if choice.card_type == '太鼓' else '首项名称'
        # find_card already confirmed this row across stock or sort observations.
        row = first_inventory_row(s.tick, choice.card_type, first_item)
        if row is None or row[0] != choice or card_slot(s.tick) != 'empty':
            raise RuntimeError('准备选卡时，结界卡库存首项或卡槽已变化')
        yield from require_transition(s, CARDS, first_item, lambda tick: (
            card_slot(tick) == 'preview' and read_card(tick, '卡槽', choice.card_type) == choice),
            timeout=4_000, first_target_stable=True)
        self.explain(s, f'已核对库存首张{choice.describe()}')
        return self.verify_public

    def verify_public(self, s, run):
        mode = self.settings.visibility
        if mode == 'public':
            yield from require_transition(s, CARDS, '公开选项', is_public, timeout=4_000)
        else:
            gate = InputGate()
            def configured(tick):
                box, selected = access_option(tick, mode)
                if box and not selected:
                    gate.target(tick, ('寄养权限', mode), box, limit=2)
                return selected
            if not (yield from wait_for(s, configured, 8000)):
                raise TimeoutError('未能核对选中的结界寄养权限')
            if mode == 'invite_only':
                yield from self.configure_friends(s)
        return self.activate

    def configure_friends(self, s):
        names = self.settings.invite_friends
        yield from require_transition(s, CARDS, '自动邀请', lambda tick: seen(tick, 'barrier_invites', '标题'))
        yield from require_transition(s, 'barrier_invites', '编辑', lambda tick: seen(tick, 'barrier_invite_edit', '人数标题'))
        def count(tick):
            return read_number(tick, 'barrier_invite_edit', '人数', r'^(\d{1,2})/30$')
        initial = yield from wait_stable(s, count, '已选邀请人数')
        if initial == 0:
            for i, name in enumerate(names):
                def nickname(tick):
                    matches = [box for text, box in ocr_rows(tick.match(locator('barrier_invite_edit', '好友昵称')))
                               if text == name]
                    return matches[0] if len(matches) == 1 else None
                box = yield from wait_stable(s, nickname, f'可信好友「{name}」')
                if not s.tick.click_area(box):
                    raise RuntimeError('选择邀请好友失败')
                yield CONTINUE
                if not (yield from wait_for(s, lambda tick: count(tick) == i + 1, 4000)):
                    raise TimeoutError('勾选好友后人数未增加')
        elif initial != len(names):
            raise RuntimeError('原有自动邀请名单与本次指定人数不同，请核对名单')
        yield from require_transition(s, 'barrier_invite_edit', '完成', lambda tick: seen(tick, 'barrier_invites', '标题'))
        def names_verified(tick):
            visible = [text for text, _ in ocr_rows(tick.match(locator('barrier_invites', '名单昵称')))]
            return True if all(visible.count(name) == 1 for name in names) else None
        yield from wait_stable(s, names_verified, '自动邀请名单中的完整昵称')
        yield from require_transition(s, 'barrier_invites', '关闭', lambda tick: self.navigator.detect(tick) is Scene.BARRIER_CARDS)

    def activate(self, s, run):
        if (self.navigator.detect(s.tick) is not Scene.BARRIER_CARDS
                or card_slot(s.tick) != 'preview'
                or read_card(s.tick, '卡槽', run.card.card_type) != run.card
                or not (is_public(s.tick) if self.settings.visibility == 'public' else access_option(s.tick, self.settings.visibility)[1])):
            raise RuntimeError('激活前的结界卡或寄养权限已变化')
        self.journal.write({'state': 'pending', **run.card.details()})
        if not click(s.tick, CARDS, '可激活'):
            raise RuntimeError('未能点击结界卡激活按钮')
        yield CONTINUE
        return self.settlement

    def settlement(self, s, run):
        expected = replace(run.card, hours=None)

        def confirmed(tick):
            if (card_slot(tick) == 'active'
                    and read_card(tick, '卡槽', expected.card_type, running=True) == expected):
                return expected
            return None

        yield from wait_stable(s, confirmed, '结界卡激活回执', timeout=12_000)
        self.journal.write({'state': 'active'})
        details = yield from self.read_countdown(s, max_seconds=run.card.hours * 3600)
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout=self.settings.wait_timeout_ms)
        public = self.settings.visibility == 'public'
        label = {'public': '公开', 'friends': '仅好友', 'invite_only': '定向邀请'}[self.settings.visibility]
        return self.finish(reason=f'已{label}激活{run.card.describe()}', public=public, card_stock=run.card_stock,
                           **run.card.details(), **details)

    def read_countdown(self, s, *, max_seconds=None):
        def read(tick):
            if not seen(tick, CARDS, '配置选中'):
                return None
            hit = tick.match(locator(CARDS, '运行中'))
            reading = countdown_reading(hit) if hit else None
            if reading is not None and reading[0] > 0 and (max_seconds is None or reading[0] <= max_seconds + 1):
                return reading
            return None

        readings = []

        def agrees(previous, current):
            if abs(previous[0] - current[0]) > 3:
                return False
            readings.extend((previous[1], current[1]))
            return True

        try:
            delay, _ = yield from wait_stable(s, read, '结界卡倒计时', agrees=agrees)
        except TimeoutError:
            self.explain(s, '结界卡已生效，剩余时间未能核对')
            return {'countdown_unconfirmed': True}
        details = {'next_due': self.clock() + delay, 'readings': readings}
        self.journal.write({'state': 'active', **details})
        self.explain(s, f'结界卡剩余时间 {readings[-1]}', **details)
        return details
