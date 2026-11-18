"""各任务共用的脚本积木：稳定按钮、截图观察、结算、战斗准备/撤退、标记、预设、加成、分享奖励。"""

import random
from dataclasses import dataclass, field
from enum import auto, Enum
from time import monotonic
from maaplus import CONTINUE, DONE, script
from .decisions import mark_region, steady_box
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


def transition(s, group, key, predicate, *, attempts=3, timeout=3000):
    for _ in range(attempts):
        if predicate(s.tick):
            return True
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


def step(tick, *, success, failure=('失败结算通用',), intermediate=('胜利结算',), choose=random.choice):
    for names, outcome in ((failure, Outcome.FAILURE), (success, Outcome.SUCCESS), (intermediate, Outcome.INTERMEDIATE)):
        for name in names:
            for variant in expand(name):
                if not tick.match(locator('结算', 'settlements/' + variant)):
                    continue
                # 同屏弹窗必须拦住结算区域点击；global guards 负责实际处理。
                if any(tick.match(locator('结算', 'guards/' + key)) for key in SOURCE.DATA['exitGuards']):
                    return Outcome.BLOCKED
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
# 预设阵容.js: offset from slider, reset list, soul preset, team, deploy.
#
# All markers/regions in this module are UNVERIFIED on live screenshots.

PRESET_ENTRIES = ('觉醒御魂预设', '个突寮突预设', '御灵预设', '地鬼预设', '探查契灵预设', '活动预设')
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


def close(s):
    for _ in range(2):
        if not panel(s.tick):
            return
        click(s.tick, 'preset', '预设滑块')
        yield CONTINUE
        if (yield from wait_for(s, lambda tick: not panel(tick), 2500)):
            return
    raise RuntimeError('Preset panel did not close')


def confirmations(s, timeout=1600):
    for _ in range(10):
        visible = yield from wait_for(s, lambda tick: any_hit(tick, 'preset_confirm', ('更换确定',)), timeout)
        if not visible:
            return
        click(s.tick, 'preset_confirm', '更换确定')
        yield CONTINUE
        yield from wait_for(s, lambda tick: not any_hit(tick, 'preset_confirm', ('更换确定',)), 1500)
        timeout = 1200
    raise RuntimeError('Preset exceeded ten confirmation dialogs')


def apply(s, value):
    group, team = (int(part) - 1 for part in value.split('-'))
    for _ in range(2):
        if not panel(s.tick):
            click_any(s.tick, '预设阵容', PRESET_ENTRIES)
            yield CONTINUE
            if not (yield from wait_for(s, panel)):
                continue
        anchor = yield from stable(s, locator('preset', '预设滑块'))
        if anchor is None:
            continue
        dx, dy = anchor[0] - 924, anchor[1] - 182
        s.tick.swipe([(466 + dx, 230 + dy), (466 + dx, min(710, 680 + dy))], duration=450)
        yield from s.sleep(1500)
        for region in (GROUP_REGIONS[group], APPLY_REGIONS[team], TEAM_REGIONS[team]):
            anchor = yield from stable(s, locator('preset', '预设滑块'))
            if anchor is None:
                raise RuntimeError('Preset anchor lost')
            s.tick.click_area(offset(region, anchor))
            yield from s.sleep(800)
            if region == APPLY_REGIONS[team]:
                yield from confirmations(s)
        if not click(s.tick, 'preset', '出战'):
            # Legacy insufficient formation: close and continue with existing team.
            yield from close(s)
            return False
        yield CONTINUE
        yield from confirmations(s)
        if (yield from wait_for(s, lambda tick: not any_hit(tick, '预设阵容', ('出战', '更换确定')), 6000)):
            yield from s.sleep(600)
            if not any_hit(s.tick, '预设阵容', ('出战', '更换确定')):
                yield from close(s)
                return True
    yield from close(s)
    return False


def optional_step(tick, config):
    if not config.preset_enabled:
        return True
    state = tick.state.setdefault('preset_application', {})
    if state.get('done'):
        return True
    if 'script' not in state:
        @script
        def run(s):
            yield from apply(s, config.preset)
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
    for marker in markers:
        yield from session.wait_gone(marker, timeout=timeout)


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
