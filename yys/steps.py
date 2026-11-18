"""各任务共用的脚本积木：稳定按钮、截图观察、结算、战斗准备/撤退、标记、预设、加成、分享奖励。"""

import random
import re
from dataclasses import dataclass, field
from enum import auto, Enum
from time import monotonic
import numpy as np
from maaplus import CONTINUE, DONE, script
from .decisions import mark_region, steady_box
from .logic import explain, preset_observed
from .ui import any_hit, click, click_any, GROUPS, locator, namespace
from .ui.screens.battle.battle import BloodUI
from .ui.screens.battle.buff_panel import BuffRowsUI, CLOSE, ROWS


# ── 通用积木 ────────────────────────────────────────────────────

def round_boundary(run, spec):
    """End of a round on a settled page: another task (e.g. a due 寄养) may take the screen here.

    The run keeps its counters. `resumed` restarts its phase clock, because the time another
    task spent on screen is not time this phase was stuck.
    """
    from maaplus import CONTINUE, YIELD
    if not spec.preemptible:
        return CONTINUE
    run.yielded = True
    return YIELD


def resumed(run, tick) -> None:
    if getattr(run, 'yielded', False):
        run.yielded = False
        run.since = now(tick)
    state = getattr(tick, 'state', None)
    paused_at = state.pop('network_resumed_from', None) if state is not None else None
    if paused_at is not None:
        # The recovery guard owned those ticks. Resume the same phase on a
        # fresh frame while the scheduler's overall task deadline still applies.
        run.since += max(0, now(tick) - max(paused_at, run.since))


def now(tick):
    return tick.context.elapsed_ms(monotonic())


@dataclass
class StableButton:
    """Continuous visibility and cooldown, local to one task execution."""
    since: float | None = None
    last_seen: float | None = None
    next_click: float = 0

    def step(self, tick, group, keys, stable_ms, cooldown_ms=0):
        current = now(tick)
        key = next((key for key in keys if tick.match(locator(group, key))), None)
        if key is None or current < self.next_click:
            self.since = self.last_seen = None
            return False
        if self.since is None or (self.last_seen is not None and current - self.last_seen > 2000):
            self.since = current
        self.last_seen = current
        if current - self.since >= stable_ms:
            click(tick, group, key)
            self.since = None
            self.next_click = current + cooldown_ms
        # Visible prepare owns the tick, including the stability wait.
        return True


def prepare_step(tick, state, stable_ms=1200):
    return state.step(tick, '准备', ('准备', '准备一'), stable_ms)


def auto_battle_step(tick, state):
    return state.step(tick, '自动战斗', ('战斗界面鬼火8',), 800, 5000)


def lock_team_step(tick, group, unlocked, locked):
    """True means still owns this tick; caller advances only after observing locked."""
    if any(tick.match(locator(group, key)) for key in locked):
        return False
    for key in unlocked:
        if click(tick, group, key):
            break
    return True


# ── 截图观察 ────────────────────────────────────────────────────

def boxes(hit):
    return tuple(hit.boxes or ((hit.box,) if hit.box else ()))


def stable(s, marker, timeout=5000):
    previous = ()
    started = now(s.tick)
    while now(s.tick) - started <= timeout:
        current = boxes(s.tick.match(marker))
        target = steady_box(previous, current)
        if target is not None:
            return target
        previous = current
        yield CONTINUE
    return None


def wait_for(s, predicate, timeout=5000):
    started = now(s.tick)
    while now(s.tick) - started <= timeout:
        if predicate(s.tick):
            return True
        yield CONTINUE
    return False


def transition(s, group, key, predicate, *, attempts=3, timeout=3000, first_target_stable=False):
    """Skip the first stability wait only when the caller verified the target on this tick."""
    for attempt in range(attempts):
        if predicate(s.tick):
            return True
        if not (first_target_stable and attempt == 0):
            target = yield from stable(s, locator(group, key), timeout)
            if target is None:
                continue
        click(s.tick, group, key)
        yield CONTINUE
        if (yield from wait_for(s, predicate, timeout)):
            return True
    return False


def require_transition(s, group, key, predicate, **kwargs):
    if not (yield from transition(s, group, key, predicate, **kwargs)):
        raise TimeoutError(f'{group}/{key}: transition not observed after bounded retries')


def region_box(region):
    left, top, right, bottom = region
    return left, top, right - left, bottom - top


# ── 结算 ────────────────────────────────────────────────────────
# 结算 v2 profiles/aliases/groups；每 tick 只点击一次，不在这里累计战斗次数。

SOURCE = GROUPS['结算']


class Outcome(Enum):
    NONE = 0
    BLOCKED = 1
    INTERMEDIATE = 2
    SUCCESS = 3
    FAILURE = 4


def expand(name, stack=()):
    name = SOURCE.DATA['aliases'].get(name, name)
    if name in stack:
        raise ValueError('settlement alias/group cycle')
    group = SOURCE.DATA['settlementGroups'].get(name)
    if group is not None:
        return tuple(child for member in group for child in expand(member, stack + (name,)))
    if name not in SOURCE.SETTLEMENTS:
        raise ValueError(f'未知结算: {name}')
    return (name,)


def record_defeat(tick, variant, hit):
    debug = getattr(getattr(tick, 'runtime', None), 'debug', None)
    if record := getattr(debug, 'record_defeat', None):
        record(tick.image, tick.context.task_name, variant, hit.box)


def step(tick, *, success, failure=('失败结算通用',), intermediate=('胜利结算',), choose=random.choice):
    for names, outcome in ((failure, Outcome.FAILURE), (success, Outcome.SUCCESS), (intermediate, Outcome.INTERMEDIATE)):
        for name in names:
            for variant in expand(name):
                hit = tick.match(locator('结算', 'settlements/' + variant))
                if not hit:
                    continue
                # 同屏弹窗必须拦住结算区域点击；global guards 负责实际处理。
                if any(tick.match(locator('结算', 'guards/' + key)) for key in SOURCE.DATA['exitGuards']):
                    return Outcome.BLOCKED
                if outcome is Outcome.FAILURE:
                    record_defeat(tick, variant, hit)
                action = SOURCE.SETTLEMENTS[variant]
                area = choose(action['areas'])
                ok = tick.click_area(area) if action['method'] == 1 else tick.click(area)
                if not ok:
                    raise RuntimeError(f'结算点击失败: {variant}')
                return outcome
    return Outcome.NONE


# ── 战斗准备与撤退 ──────────────────────────────────────────────
# Battle preparation/withdrawal, separate from target selection and navigation.

RETURNS = ('默认返回', '含青主题', '寒雪主题', '花踪主题', '金秋主题', '藏金主题',
           '幽芳主题', '之邦主题', '之境主题', '圣域主题', '蝶舞主题', '登云主题', '招财主题', '茨球返回')


class Withdrawal(Enum):
    RETURN = auto()
    CONFIRM = auto()
    RESULT = auto()


def withdraw(tick, state):
    if state is Withdrawal.RETURN:
        ready = tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景'))
        if ready and click_any(tick, '返回', RETURNS):
            return Withdrawal.CONFIRM
    elif state is Withdrawal.CONFIRM and click(tick, 'battle_exit_dialog', '退出确认'):
        return Withdrawal.RESULT
    return state


def fight(tick, run, stable_ms, marking=None):
    if prepare_step(tick, run.prepare, stable_ms):
        return
    if auto_battle_step(tick, run.auto):
        return
    if marking and marking.enabled and tick.match(locator('battle', '准备_检测在战斗场景')):
        marking.step(tick)


# ── 画面步骤 ────────────────────────────────────────────────────
# Per-tick input gate: two equal observations, >=3s between inputs, bounded retries.
#
# Only call from the owning screen. A generic button is never evidence of a page.
# The return value means input was sent; callers still own their screen while waiting.

@dataclass
class InputGate:
    previous: tuple | None = None
    next_at: float = 0
    attempts: dict = field(default_factory=dict)
    serial: int = 0

    def reset(self):
        self.previous = None
        self.attempts.clear()

    def click(self, tick, group, key, *, area=None, limit=6):
        hit = tick.match(locator(group, key))
        if not hit or not hit.box:
            self.previous = None
            return False
        return self.target(tick, (group, key), tuple(hit.box),
                           area or namespace(group).CLICK_AREAS.get(key) or hit.box, limit)

    def target(self, tick, identity, box, area=None, limit=6):
        observation = (identity, tuple(box))
        ready = self.previous == observation
        self.previous = observation
        if not ready or now(tick) < self.next_at:
            return False
        count = self.attempts.get(identity, 0)
        if count >= limit:
            raise TimeoutError(f'{identity}: click did not advance after {limit} attempts')
        sent = tick.click_area(area or box)
        self.attempts[identity] = count + 1
        self.previous = None
        self.next_at = now(tick) + 3000
        self.serial += 1
        return bool(sent)


def settlement(tick, gate, *, success, failure=('失败结算通用',), intermediate=('胜利结算',)):
    """The existing settlement profiles with stable observation before input."""
    for names, outcome in ((failure, Outcome.FAILURE), (success, Outcome.SUCCESS), (intermediate, Outcome.INTERMEDIATE)):
        for name in names:
            for variant in expand(name):
                key = 'settlements/' + variant
                hit = tick.match(locator('结算', key))
                if not hit:
                    continue
                if any(tick.match(locator('结算', 'guards/' + k)) for k in SOURCE.DATA['exitGuards']):
                    return Outcome.BLOCKED
                if outcome is Outcome.FAILURE:
                    record_defeat(tick, variant, hit)
                action = SOURCE.SETTLEMENTS[variant]
                area = action['areas'][0]
                if action['method'] != 1:
                    area = (*area, 1, 1)
                gate.click(tick, '结算', key, area=area)
                return outcome
    return Outcome.NONE


def prepare(tick, gate):
    for key in ('准备', '准备一'):
        if tick.match(locator('准备', key)):
            gate.click(tick, '准备', key)
            return True
    return False


def withdraw_stable(tick, state, gate):
    """Shared withdrawal policy, with stable boxes and cooldown for Round 5 callers."""
    if state is Withdrawal.RETURN:
        if not (tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景'))):
            return state
        for key in RETURNS:
            if tick.match(locator('返回', key)):
                if gate.click(tick, '返回', key):
                    return Withdrawal.CONFIRM
                return state
    elif state is Withdrawal.CONFIRM:
        if gate.click(tick, 'battle_exit_dialog', '退出确认'):
            return Withdrawal.RESULT
    return state


# ── 标记 ────────────────────────────────────────────────────────
# Optional, once per battle; never scan bars when disabled. UNVERIFIED markers.

class Marking:
    def __init__(self, enabled, position):
        self.enabled = enabled
        self.position = position
        self.attempts = 0
        self.next_at = 0
        self.previous = ()
        self.done = False

    def step(self, tick):
        if not self.enabled or self.done or self.attempts >= 3 or now(tick) < self.next_at:
            return False
        region = mark_region(boxes(tick.match(BloodUI.bars)), self.position)
        current = (region,) if region else ()
        target = steady_box(self.previous, current)
        self.previous = current
        self.attempts += 1
        self.next_at = now(tick) + 1200
        if target:
            tick.click_area(target)
            self.done = True
            return True
        return False


# ── 预设阵容 ────────────────────────────────────────────────────
# 旧配置按组号和队号定位。命名配置用画面中的组名和队名定位。

PRESET_ENTRIES = ('觉醒御魂预设', '个突寮突预设', '御灵预设', '地鬼预设', '探查契灵预设', '活动预设')
EXPLORATION_PRESET_ENTRY = ('explore_map', '队伍预设')
RAID_PRESET_ENTRY = ('raid_target_dialog', '个突寮突预设')
DIGUI_PRESET_ENTRY = ('digui_challenge', '地鬼预设')
INVESTIGATION_PRESET_ENTRY = ('qiling_challenge', '探查契灵预设')
CONTRACT_PRESET_ENTRY = ('qiling_challenge', '结契队伍预设')
HERO_EXPERIENCE_PRESET_ENTRY = ('hero_experience_challenge', '队伍预设')
HERO_SKILL_PRESET_ENTRY = ('hero_skill_challenge', '队伍预设')
PRESET_PANELS = {
    RAID_PRESET_ENTRY: '突破',
    DIGUI_PRESET_ENTRY: '地鬼',
    INVESTIGATION_PRESET_ENTRY: '探查',
    CONTRACT_PRESET_ENTRY: '结契',
    HERO_EXPERIENCE_PRESET_ENTRY: '英杰',
    HERO_SKILL_PRESET_ENTRY: '英杰',
}
GROUP_REGIONS = ((417,167,515,206), (418,218,512,253), (417,267,512,308),
                 (416,318,510,355), (416,369,512,405), (417,420,510,457),
                 (417,469,514,507), (418,512,510,532))
TEAM_REGIONS = ((548,168,792,241), (554,263,793,339), (552,359,787,434), (548,454,778,478))
APPLY_REGIONS = ((880,176,893,187), (880,272,893,282), (880,368,894,379), (880,464,893,475))


def offset(region, anchor):
    x, y, width, height = region_box(region)
    return x + anchor[0] - 924, y + anchor[1] - 182, width, height


def panel(tick):
    return bool(tick.match(locator('preset', '预设滑块')))


def preset_area(s, area):
    if not s.tick.click_area(area):
        raise RuntimeError('预设面板点击失败')
    yield CONTINUE


def preset_name(text):
    # The game sometimes puts the row number in the same OCR result as the name.
    if '【' in text and text.split('【', 1)[0].strip().isdigit():
        text = text[text.index('【'):]
    return ''.join(char for char in text.casefold() if char.isalnum())


_ANNOTATED_PRESET = re.compile(r'^\s*\d*\s*【([^】]+)】[^【/／]+$')


def preset_label(tick, key, name):
    hit = tick.match(locator('preset', key))
    labels = list(zip(hit.texts, hit.boxes))
    if not labels and hit.text and hit.box:
        labels = [(hit.text, hit.box)]
    matching = [box for text, box in labels if preset_name(text) == name]
    if not matching:
        # A single bracketed name can also carry a note such as a skill-lock setting.
        matching = [box for text, box in labels
                    if (label := _ANNOTATED_PRESET.fullmatch(text)) and preset_name(label[1]) == name]
    return matching[0] if len(matching) == 1 else None


def preset_row_marker(tick, key, label):
    candidates = boxes(tick.match(locator('preset', key)))
    matching = [box for box in candidates if abs(box[1] - label[1]) <= 19]
    return matching[0] if len(matching) == 1 else None


def find_preset_label(s, key, name, *, scrolls, panel_key='预设滑块', row_marker=None):
    normalized = preset_name(name)
    marker = locator('preset', panel_key)
    x, y, width, height = locator('preset', key).roi
    column = x + width // 2
    top, bottom = (column, y + 42), (column, y + height - 28)

    def visible_row():
        label = preset_label(s.tick, key, normalized)
        if label and (row_marker is None or preset_row_marker(s.tick, row_marker, label)):
            return label

    def row_pixels(tick):
        frame = tick.image
        if isinstance(frame, np.ndarray) and frame.ndim == 3 and frame.shape[2] >= 2:
            return frame[y:y + height:3, x:x + width:3, 1].tobytes()

    for path, count in (([top, bottom], 4), ([bottom, top], scrolls)):
        for _ in range(count):
            if not s.tick.match(marker):
                raise RuntimeError('选择预设时面板已关闭')
            if label := visible_row():
                return label
            before = row_pixels(s.tick)
            s.tick.swipe(path, duration=650)
            yield CONTINUE
            if not before:
                yield from s.sleep(550)
                continue
            deadline = now(s.tick) + 550
            previous = None
            while now(s.tick) < deadline:
                current = row_pixels(s.tick)
                # Use two fresh, identical text crops only after the swipe changed the list.
                if current and current == previous and current != before and s.tick.match(marker):
                    break
                previous = current
                yield CONTINUE
    if s.tick.match(marker) and (label := visible_row()):
        return label
    raise RuntimeError(f'未找到预设「{name}」')


def select_preset_group(s, group, *, prefix='', panel_key='预设滑块'):
    group_marker = prefix + '选中小组边框'
    group_label = yield from find_preset_label(s, prefix + '预设组名', group, scrolls=4, panel_key=panel_key)
    if not preset_row_marker(s.tick, group_marker, group_label):
        yield from preset_area(s, group_label)
        if not (yield from wait_for(s, lambda tick: preset_row_marker(tick, group_marker, group_label))):
            raise RuntimeError(f'没有确认已切换到预设组「{group}」')
    preset_observed(s.tick, f'已选中小组「{group}」')


def select_preset_team(s, team, *, prefix='', panel_key='预设滑块', row_marker=None):
    team_marker = prefix + '选中队伍边框'
    team_key = prefix + '预设队名'
    team_label = yield from find_preset_label(s, team_key, team, scrolls=10, panel_key=panel_key, row_marker=row_marker)
    if not preset_row_marker(s.tick, team_marker, team_label):
        # Press the blank part of the name row, away from the buttons and portraits.
        x, _, width, _ = locator('preset', team_key).roi
        yield from preset_area(s, (x + width - 20, team_label[1], 20, team_label[3]))
        if not (yield from wait_for(s, lambda tick: preset_row_marker(tick, team_marker, team_label))):
            raise RuntimeError(f'没有确认已选中预设队伍「{team}」')
    preset_observed(s.tick, f'已选中队伍「{team}」')
    return team_label


def choose_named_preset(s, value, *, prefix=''):
    group, team = value.split('/', 1)
    yield from select_preset_group(s, group, prefix=prefix)
    soul_marker = prefix + '御魂快捷更换'
    team_label = yield from select_preset_team(s, team, prefix=prefix, row_marker=soul_marker)
    soul = preset_row_marker(s.tick, soul_marker, team_label)
    if soul is None:
        raise RuntimeError(f'未识别到「{team}」的御魂快捷更换按钮')
    return soul


def preset_anchor(s):
    anchor = yield from stable(s, locator('preset', '预设滑块'))
    if anchor is None:
        raise RuntimeError('预设面板未稳定')
    return anchor


def choose_numbered_preset(s, value, *, verify_prefix=''):
    group, team = (int(part) - 1 for part in value.split('-'))
    anchor = yield from preset_anchor(s)
    dx, dy = anchor[0] - 924, anchor[1] - 182
    s.tick.swipe([(466 + dx, 230 + dy), (466 + dx, min(710, 680 + dy))], duration=450)
    yield CONTINUE
    yield from s.sleep(1200)
    group_area = offset(GROUP_REGIONS[group], (yield from preset_anchor(s)))
    group_marker = verify_prefix + '选中小组边框'
    if not verify_prefix or not preset_row_marker(s.tick, group_marker, group_area):
        yield from preset_area(s, group_area)
        yield from s.sleep(600)
    if verify_prefix:
        if not preset_row_marker(s.tick, group_marker, group_area):
            raise RuntimeError(f'没有确认{verify_prefix}预设的第 {group + 1} 组')
        preset_observed(s.tick, f'已选中第 {group + 1} 组')
    # Reset the team list before using row positions. The panel can open scrolled
    # to the previously deployed team in the middle of the group.
    s.tick.swipe([(735 + dx, 208 + dy), (735 + dx, min(709, 690 + dy))], duration=500)
    yield CONTINUE
    yield from s.sleep(800)
    anchor = yield from preset_anchor(s)
    team_area = offset(TEAM_REGIONS[team], anchor)
    if not verify_prefix:
        yield from preset_area(s, team_area)
        yield from s.sleep(400)
        return offset(APPLY_REGIONS[team], (yield from preset_anchor(s)))

    def selected_soul(tick):
        if preset_row_marker(tick, verify_prefix + '选中队伍边框', team_area):
            return preset_row_marker(tick, verify_prefix + '御魂快捷更换', team_area)

    soul = selected_soul(s.tick)
    if not soul:
        yield from preset_area(s, team_area)
        yield from wait_for(s, selected_soul, 400)
        soul = selected_soul(s.tick)
    if not soul:
        raise RuntimeError(f'没有确认{verify_prefix}预设的第 {team + 1} 队与同排御魂按钮')
    preset_observed(s.tick, f'已选中第 {team + 1} 队')
    return soul


def soul_state(tick):
    if tick.match(locator('preset', '预设御魂未保存')):
        return 'missing'
    if tick.match(locator('preset_confirm', '契灵替换')):
        return 'contract'
    if tick.match(locator('preset_confirm', '更换预设御魂')):
        return 'confirm'
    if tick.match(locator('preset', '预设御魂已使用')):
        return 'applied'
    return ''


def after_soul_confirmation(tick, previous, panel_marker):
    state = soul_state(tick)
    if state != previous:
        return state or ('panel' if tick.match(panel_marker) else '')


def apply_preset_souls(s, soul, value, *, panel_key='预设滑块'):
    marker = locator('preset', panel_key)
    if soul_state(s.tick):
        if not (yield from wait_for(s, lambda tick: not soul_state(tick), 3500)):
            raise TimeoutError('上一条预设提示仍在屏幕上')
    state = ''
    for confirmations_left in range(3, -1, -1):
        if not state:
            yield from preset_area(s, soul)
            if not (yield from wait_for(s, soul_state, 3000)):
                raise TimeoutError(f'「{value}」御魂更换未出现确认或成功提示')
            state = soul_state(s.tick)
        if state == 'applied':
            preset_observed(s.tick, '已识别全队使用预设的提示')
            return
        if state == 'missing':
            raise RuntimeError(f'「{value}」尚未保存全队式神的预设御魂')
        if not confirmations_left:
            break
        preset_observed(s.tick, '已识别契灵替换提示' if state == 'contract' else '已识别御魂更换提示')
        button = '契灵替换确定' if state == 'contract' else '更换确定'
        if not click(s.tick, 'preset_confirm', button):
            raise RuntimeError(f'「{value}」未识别到{button}按钮')
        if state == 'contract':
            explain(s.tick, f'确认替换预设契灵 · {value}')
        yield CONTINUE
        previous = state
        if not (yield from wait_for(s, lambda tick: after_soul_confirmation(tick, previous, marker), 3500)):
            raise TimeoutError('御魂更换确认后未返回预设面板')
        state = after_soul_confirmation(s.tick, previous, marker)
        if state == 'panel':
            # The panel can reappear before a brief success toast. Ignore flashes of the old confirmation.
            yield from wait_for(s, lambda tick: soul_state(tick) not in ('', previous), 1800)
            state = soul_state(s.tick)
    raise TimeoutError(f'「{value}」未确认全队使用预设御魂和阴阳术')


def close_exploration_preset(s):
    def on_map(tick):
        return (not panel(tick) and tick.match(locator('explore_map', '探索界面'))
                and tick.match(locator('explore_map', '式神录')))

    for _ in range(2):
        if panel(s.tick):
            # A second press on the preset icon reopens the picker. The margin
            # above the monsters dismisses the picker without selecting a target.
            yield from preset_area(s, (300, 145, 10, 10))
        if (yield from wait_for(s, on_map, 2500)):
            return
    raise TimeoutError('探索预设关闭后未确认回到章节地图')


def apply(s, value, *, entry=None):
    if not panel(s.tick):
        if entry is not None:
            if not (yield from wait_for(s, lambda tick: tick.match(locator(*entry)))):
                raise TimeoutError(f'未识别到 {entry[0]}/{entry[1]}')
            click(s.tick, *entry)
        elif not click_any(s.tick, '预设阵容', PRESET_ENTRIES):
            raise RuntimeError('未识别到队伍预设入口')
        yield CONTINUE
        if not (yield from wait_for(s, panel)):
            raise TimeoutError('点击后未打开队伍预设面板')
    if soul_state(s.tick) in ('confirm', 'contract'):
        raise RuntimeError('进入时已有御魂更换确认，需要核对待处理预设')
    preset_observed(s.tick, '已打开队伍预设面板')
    exploration = entry == EXPLORATION_PRESET_ENTRY
    prefix = '探索' if exploration else ''
    if entry in PRESET_PANELS:
        prefix = PRESET_PANELS[entry]
        slider = locator('preset', prefix + '预设滑块')
        if not (yield from wait_for(s, lambda tick: tick.match(slider), 2500)):
            raise RuntimeError(f'未确认「{prefix}」的预设面板布局')
    if '/' in value:
        soul = yield from choose_named_preset(s, value, prefix=prefix)
    else:
        verify_row = entry == EXPLORATION_PRESET_ENTRY or (entry in PRESET_PANELS and entry != RAID_PRESET_ENTRY)
        verify_prefix = prefix if verify_row else ''
        soul = yield from choose_numbered_preset(s, value, verify_prefix=verify_prefix)
    yield from apply_preset_souls(s, soul, value)
    if exploration:
        yield from close_exploration_preset(s)
        explain(s.tick, f'探索预设御魂已确认 · {value}')
        return True
    explain(s.tick, f'已确认预设御魂和阴阳术 · {value}')
    deploy = '地鬼出战' if entry == DIGUI_PRESET_ENTRY else '出战'
    if not panel(s.tick) or not click(s.tick, 'preset', deploy):
        raise RuntimeError(f'无法让预设「{value}」出战')
    yield CONTINUE
    if not (yield from wait_for(s, lambda tick: tick.match(locator('preset', '预设出战成功')), 2500)):
        raise TimeoutError(f'「{value}」出战后未识别到设置成功')
    if not (yield from wait_for(s, lambda tick: not panel(tick), 2500)):
        raise TimeoutError('出战成功后预设面板未关闭')
    explain(s.tick, f'已确认预设队伍出战 · {value}')
    return True


def optional_step(tick, config, *, entry=None):
    if not getattr(config, 'preset_enabled', False):
        return True
    state = tick.state.setdefault('preset_application', {})
    if state.get('done'):
        return True
    if 'script' not in state:
        @script
        def run(s):
            yield from apply(s, config.preset, entry=entry)
            return DONE
        state['script'] = run
    if state['script'](tick) is DONE:
        state['done'] = True
    # Always relinquish the action tick before the caller scans the board.
    return False


# ── 加成开关 ────────────────────────────────────────────────────
# 加成面板有限子脚本；先识别行名，再验证开/关，绝不把未知状态当关闭。

BUFF_ENTRIES = ('封魔界面加成', '挑战界面加成', '组队加成', '局内加成', '探索主界面加成')
LABELS = {'觉醒加成': ('觉醒加成',), '御魂加成': ('御魂加成',), '封魔加成': ('封魔加成',),
          '金币加成': ('金币一百', '金币五十'), '经验加成': ('经验一百', '经验五十'),
          '金币经验加成': ('金币一百', '金币五十', '经验一百', '经验五十')}


def switch_buffs(session, names, enabled, timeout):
    if not names:
        return
    all_labels = tuple(dict.fromkeys(k for name in names for k in LABELS[name]))
    markers = tuple(locator('加成管理', key) for key in all_labels)
    if not any(session.tick.match(mark) for mark in markers):
        yield from session.wait_any(*(locator('加成管理', key) for key in BUFF_ENTRIES), timeout=timeout)
        click_any(session.tick, '加成管理', BUFF_ENTRIES)
        yield
    yield from session.wait_any(*markers, timeout=timeout)
    rows = set()
    # Detect selected groups before acting; all variants that are present are handled.
    for name in names:
        hits = [session.tick.match(locator('加成管理', key)) for key in LABELS[name]]
        found = False
        for hit in hits:
            if not hit or hit.box is None:
                continue
            center = hit.box[1] + hit.box[3] / 2
            row = next((i for i, (lo, hi, _) in enumerate(ROWS) if lo <= center <= hi), None)
            if row is None:
                raise RuntimeError(f'加成行坐标超出已知范围: {name} {hit.box}')
            found = True
            rows.add(row)
        if not found:
            raise RuntimeError(f'加成面板未找到指定加成: {name}')
    for index in sorted(rows):
        desired = getattr(BuffRowsUI, f'{"ON" if enabled else "OFF"}_{index}')
        opposite = getattr(BuffRowsUI, f'{"OFF" if enabled else "ON"}_{index}')
        yield from session.wait_any(desired, opposite, timeout=timeout)
        if not session.tick.match(desired):
            if not session.tick.click_area(ROWS[index][2]):
                raise RuntimeError('加成切换点击失败')
            yield
            yield from session.wait(desired, timeout=timeout)
    if not session.tick.click_area(CLOSE):
        raise RuntimeError('加成面板关闭失败')
    yield
    started = now(session.tick)
    # A closing animation can hide different labels on different frames.
    while any(session.tick.match(marker) for marker in markers):
        if now(session.tick) - started >= timeout:
            raise TimeoutError('未确认加成面板已关闭')
        yield CONTINUE


def make_buff_script(names, enabled, timeout):
    @script(default_timeout=timeout)
    def run(session):
        yield from switch_buffs(session, names, enabled, timeout)
    return run


# ── 分享奖励 ────────────────────────────────────────────────────
# Game QR reward only; no external application/contact is opened. UNVERIFIED.

def share(s, group, entry, timeout=30000):
    started = now(s.tick)
    opened = False
    claimed = False
    attempts = 0
    while now(s.tick) - started < timeout:
        if not opened:
            if not click(s.tick, group, entry):
                return False
            opened = True
            yield CONTINUE
            continue
        if click(s.tick, group, '获得奖励'):
            claimed = True
            yield CONTINUE
            continue
        if click(s.tick, group, '分享二维码'):
            yield CONTINUE
            continue
        if any_hit(s.tick, group, ('分享微信', '分享微信页')):
            if claimed or not any_hit(s.tick, group, ('分享首次',)) or attempts >= 3:
                click(s.tick, group, '分享微信页')
                yield CONTINUE
                if not any_hit(s.tick, group, ('分享微信', '分享微信页')):
                    return claimed
            elif click(s.tick, group, '分享微信'):
                attempts += 1
                yield from s.sleep(1000)
        yield CONTINUE
    raise TimeoutError(f'{group}: share did not return')
