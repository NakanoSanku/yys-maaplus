"""Place the highest-star card in the selected inventory category with public fostering."""
from dataclasses import dataclass, replace
from operator import eq
import re

from maaplus import CONTINUE
from .common import Handler, HandlerRun, Status, navigate
from ..decisions import steady_box
from ..navigation import Scene
from ..persistence import Journal
from ..settings import BARRIER_CARD_TYPES
from ..steps import boxes, now, require_transition
from ..ui import click, locator


CARDS = 'barrier_cards'
INVITES = 'barrier_invites'
EDIT = 'barrier_invite_edit'
HOURLY_BONUSES = {
    '太鼓': ('勾玉', 'jade_per_hour'),
    '斗鱼': ('体力', 'stamina_per_hour'),
    '伞室内': ('金币', 'gold_per_hour'),
    '特殊变异': ('随机奖励', 'random_rewards_per_hour'),
}
RATE_SUFFIX = r'[+＋]([1-9]\d{0,5})[/／]h'


def seen(tick, screen, key):
    return bool(tick.match(locator(screen, key)))


def read_text(tick, screen, key):
    hit = tick.match(locator(screen, key))
    return re.sub(r'\s+', '', hit.text or '') if hit else ''


def read_number(tick, screen, key, pattern):
    match = re.fullmatch(pattern, read_text(tick, screen, key), re.IGNORECASE)
    return int(match.group(1)) if match else None


def invite_count(tick):
    if not seen(tick, EDIT, '人数标题') or not seen(tick, EDIT, '完成'):
        return None
    return read_number(tick, EDIT, '人数', r'(30|[12]\d|\d)/30')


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


def card_slot(tick):
    if not seen(tick, CARDS, '配置选中'):
        return None
    if seen(tick, CARDS, '空卡槽'):
        return 'empty'
    if seen(tick, CARDS, '可激活'):
        return 'preview'
    timer = tick.match(locator(CARDS, '运行中'))
    if timer:
        for text in timer.texts or (timer.text or '',):
            value = re.sub(r'\s+', '', text).replace('：', ':')
            if re.fullmatch(r'(?:剩余时间:?)?(?:(?:0小时)?0分(?:钟)?0秒|0{1,2}:00:00)', value):
                return 'expired'
        return 'active'
    return None


def wait_stable(s, read, label, timeout=5_000, *, agrees=eq):
    started = now(s.tick)
    previous = None
    while now(s.tick) - started <= timeout:
        value = read(s.tick)
        if value is not None and previous is not None and agrees(previous, value):
            return value
        previous = value
        yield CONTINUE
    raise TimeoutError(f'未能稳定识别{label}')


@dataclass
class BarrierCardRun(HandlerRun):
    card: BarrierCard | None = None


class BarrierCardHandler(Handler):
    run_type = BarrierCardRun

    def __init__(self, settings, navigator, journal=None):
        super().__init__(settings, navigator)
        self.journal = journal or Journal('barrier_card')

    def start(self, s, run):
        state = yield from wait_stable(s, card_slot, '结界卡状态')
        pending = self.journal.read().get('state') == 'pending'
        if state == 'active':
            if pending:
                self.journal.write({'state': 'active'})
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '已经有生效的结界卡')
        if state == 'expired' and not pending:
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '上一张结界卡已经到期，奖励待领取')
        if pending:
            raise RuntimeError('上次结界卡激活结果待核对，请检查自己的结界卡')
        if state == 'preview':
            yield from navigate(s, self.navigator, Scene.BARRIER)
            yield from navigate(s, self.navigator, Scene.BARRIER_CARDS)
            if (yield from wait_stable(s, card_slot, '空结界卡槽')) != 'empty':
                raise RuntimeError('重新打开结界后卡槽仍未空出')
        return self.choose_card

    def choose_card(self, s, run):
        filter_stable = False
        for card_type in self.settings.card_types:
            first_item = '首项太鼓' if card_type == '太鼓' else '首项名称'
            choice, filter_stable = yield from self.find_card(s, card_type, first_item, filter_stable=filter_stable)
            if choice is None:
                continue
            run.card = choice
            yield from require_transition(s, CARDS, first_item, lambda tick: (
                card_slot(tick) == 'preview' and read_card(tick, '卡槽', card_type) == choice),
                timeout=4_000, first_target_stable=True)
            self.explain(s, f'已核对库存首张{choice.describe()}')
            return self.verify_public

        missing = list(self.settings.card_types)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(Status.SKIPPED, f'所选卡种均无库存（{"、".join(missing)}）', missing_card_types=missing)

    def find_card(self, s, card_type, first_item, *, filter_stable=False):
        filter_selected = '已筛' + card_type
        if seen(s.tick, CARDS, '卡种菜单') or not seen(s.tick, CARDS, filter_selected):
            yield from require_transition(s, CARDS, '打开卡种', lambda tick: seen(tick, CARDS, '卡种菜单'),
                                          timeout=4_000, first_target_stable=filter_stable)
            yield from require_transition(s, CARDS, '选' + card_type, lambda tick: (
                not seen(tick, CARDS, '卡种菜单') and seen(tick, CARDS, filter_selected)), timeout=4_000)

        def inventory(tick):
            if not seen(tick, CARDS, filter_selected) or seen(tick, CARDS, '卡种菜单'):
                return None
            quantity = read_number(tick, CARDS, '库存数量', r'(\d{1,5})/10000')
            if not quantity:
                if quantity == 0 and not seen(tick, CARDS, '首项时长'):
                    arrow = tick.match(locator(CARDS, '打开卡种'))
                    return False, '打开卡种', (arrow.box,) if arrow.box else ()
                if not read_card(tick, '首项', card_type):
                    return None
            descending = tick.match(locator(CARDS, '星级降序'))
            if descending:
                return True, '星级降序', boxes(descending)
            return True, '星级升序', boxes(tick.match(locator(CARDS, '星级升序')))

        control_stable = False

        def stock_agrees(previous, current):
            nonlocal control_stable
            was_available, previous_control, previous_boxes = previous
            available, control, positions = current
            if was_available != available:
                return False
            # The next control can be checked on the two frames that confirm stock.
            control_stable = control == previous_control and steady_box(previous_boxes, positions) is not None
            return True

        available, order, _ = yield from wait_stable(s, inventory, f'{card_type}库存', agrees=stock_agrees)
        if not available:
            return None, control_stable
        if order == '星级降序':
            # Reset a list that might already be scrolled before selecting its first entry.
            yield from require_transition(s, CARDS, '星级降序', lambda tick: seen(tick, CARDS, '星级升序'),
                                          timeout=4_000, first_target_stable=control_stable)
        yield from require_transition(s, CARDS, '星级升序', lambda tick: seen(tick, CARDS, '星级降序'),
                                      timeout=4_000, first_target_stable=order == '星级升序' and control_stable)

        def first(tick):
            if not (seen(tick, CARDS, '星级降序') and seen(tick, CARDS, filter_selected)):
                return None
            card = read_card(tick, '首项', card_type)
            return (card, boxes(tick.match(locator(CARDS, first_item)))) if card else None

        card, _ = yield from wait_stable(s, first, f'{card_type}库存首项', agrees=lambda previous, current: (
            previous[0] == current[0] and steady_box(previous[1], current[1]) is not None))
        return card, False

    def verify_public(self, s, run):
        yield from require_transition(s, CARDS, '公开选项', is_public, timeout=4_000)
        yield from require_transition(s, CARDS, '自动邀请', lambda tick: seen(tick, INVITES, '标题'),
                                      timeout=4_000)
        yield from require_transition(s, INVITES, '编辑', lambda tick: seen(tick, EDIT, '人数标题'),
                                      timeout=4_000)

        def edit_observation(tick):
            count = invite_count(tick)
            if count is None:
                return None
            done = tick.match(locator(EDIT, '完成')).box
            return count, (done,) if done else ()

        count, _ = yield from wait_stable(s, edit_observation, '自动邀请人数和完成按钮', agrees=lambda a, b: (
            a[0] == b[0] and steady_box(a[1], b[1]) is not None))
        yield from require_transition(s, EDIT, '完成', lambda tick: seen(tick, INVITES, '标题'),
                                      timeout=4_000, first_target_stable=True)
        yield from require_transition(s, INVITES, '关闭', lambda tick: (
            not seen(tick, INVITES, '标题') and card_slot(tick) == 'preview'), timeout=4_000)
        if count:
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, f'自动邀请名单有 {count} 位好友，公开放卡已跳过',
                               invite_count=count)
        return self.activate

    def activate(self, s, run):
        if (self.navigator.detect(s.tick) is not Scene.BARRIER_CARDS
                or card_slot(s.tick) != 'preview'
                or read_card(s.tick, '卡槽', run.card.card_type) != run.card
                or not is_public(s.tick)):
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
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason=f'已公开激活{run.card.describe()}', public=True, **run.card.details())
