"""各任务共用的脚本积木：稳定按钮、截图观察、结算、战斗准备/撤退、标记、加成、分享奖励。预设阵容见 presets.py。"""

import random
from dataclasses import dataclass, field
from enum import auto, Enum
from functools import lru_cache
from time import monotonic
from maaplus import CONTINUE, YIELD, script
from .decisions import mark_region, steady_box
from .logic import explain
from .ui import any_hit, click, click_any, GROUPS, locator, namespace
from .ui.screens.battle.battle import BloodUI
from .ui.screens.battle.buff_panel import BuffRowsUI, CLOSE, ROWS
from .ui.screens.common.chat_panel import ChatPanelUI, chat_panel_visible
from .ui.screens.daily.blessing_dialog import BLANK_DISMISS_AREA, BlessingDialogUI, focused_blessing_dialog
from .ui.screens.daily.signin import SIGNIN_BLANK_AREA, SigninUI, signin_card_visible


# ── 通用积木 ────────────────────────────────────────────────────

def round_boundary(run, spec):
    """End of a round on a settled page: another task (e.g. a due 寄养) may take the screen here.

    The run keeps its counters. `resumed` restarts its phase clock, because the time another
    task spent on screen is not time this phase was stuck.
    """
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
        key = None
        if current >= self.next_click:
            key = next((key for key in keys if tick.match(locator(group, key))), None)
        if key is None:
            self.since = self.last_seen = None
            return False
        if self.since is None or (self.last_seen is not None and current - self.last_seen > max(15000, stable_ms * 3)):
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
    state = getattr(tick, 'state', None)
    key = ('lock_team_cooldown', group, locked)
    if any(tick.match(locator(group, k)) for k in locked):
        if state is not None:
            state.pop(key, None)
        return False
    current = now(tick) if state is not None else 0
    if state is not None and current < state.get(key, 0):
        return True
    for k in unlocked:
        if click(tick, group, k):
            if state is not None:
                state[key] = current + 1500
            break
    return True


# ── 截图观察 ────────────────────────────────────────────────────

def boxes(hit):
    return tuple(hit.boxes or ((hit.box,) if hit.box else ()))


def ocr_rows(hit):
    rows = tuple(zip(hit.texts, hit.boxes))
    return rows or (((hit.text, hit.box),) if hit.text and hit.box else ())


def unique_text_row(rows, label):
    matching = [box for text, box in rows if text == label]
    return matching[0] if len(matching) == 1 else None


def challenge_row_selected(tick, row, marker):
    if row is None:
        return False
    band = tick.match(marker).box
    return bool(band and abs(row[1] + row[3] / 2 - band[1] - band[3] / 2) <= 18)


def _adjust_for_recovery(tick, started, last_paused_at):
    state = getattr(tick, 'state', None)
    paused_at = state.get('network_resumed_from') if state is not None else None
    if paused_at is not None and paused_at != last_paused_at:
        started += max(0, now(tick) - max(paused_at, started))
        last_paused_at = paused_at
    return started, last_paused_at


def stable_row(s, read_row, timeout):
    previous = ()
    started = now(s.tick)
    last_paused = None
    while True:
        started, last_paused = _adjust_for_recovery(s.tick, started, last_paused)
        row = read_row(s.tick)
        current = (row,) if row else ()
        target = steady_box(previous, current)
        if target is not None:
            return target
        previous = current
        if now(s.tick) - started > timeout:
            return None
        yield CONTINUE


def stable(s, marker, timeout=5000):
    previous = ()
    started = now(s.tick)
    last_paused = None
    while True:
        started, last_paused = _adjust_for_recovery(s.tick, started, last_paused)
        current = boxes(s.tick.match(marker))
        target = steady_box(previous, current)
        if target is not None:
            return target
        previous = current
        if now(s.tick) - started > timeout:
            return None
        yield CONTINUE


def wait_for(s, predicate, timeout=5000):
    started = now(s.tick)
    last_paused = None
    while True:
        started, last_paused = _adjust_for_recovery(s.tick, started, last_paused)
        if predicate(s.tick):
            return True
        if now(s.tick) - started > timeout:
            return False
        yield CONTINUE


def close_signin_card(tick):
    """Dismiss the topmost sign-in card and recheck on the next screenshot."""
    if not signin_card_visible(tick):
        tick.state.pop('signin_close_attempts', None)
        return False
    attempts = tick.state.setdefault('signin_close_attempts', set())
    cross = tick.match(SigninUI.签文关闭红叉)
    if 'cross' not in attempts and cross:
        target, area = 'cross', cross.box
    elif 'blank' not in attempts:
        target, area = 'blank', SIGNIN_BLANK_AREA
    else:
        raise TimeoutError('签文弹窗未能关闭')
    if not tick.click_area(area, post_delay=900):
        raise RuntimeError('签文弹窗关闭点击失败')
    attempts.add(target)
    return True


def clear_navigation_overlays(tick):
    """Pause navigation on an obscured frame, even when the chat arrow is missing."""
    if close_signin_card(tick):
        return True
    if not chat_panel_visible(tick):
        return False
    if arrow := tick.match(ChatPanelUI.收起):
        if not arrow.click(post_delay=700):
            raise RuntimeError('聊天面板收起点击失败')
        explain(tick, '点击聊天面板的收起箭头', cleanup=True)
    return True


ANDROID_BACK = 4


def controller_job(tick, operation, *args):
    method = getattr(getattr(tick.runtime, 'controller', None), operation, None)
    if method is None:
        return False
    try:
        return bool(method(*args).wait().succeeded)
    except (OSError, RuntimeError, ValueError):
        return False


def close_blessing_dialog(tick):
    if focused_blessing_dialog(tick):
        attempts, retry_at = tick.state.get('blessing_focus_cleanup', (0, 0))
        current = now(tick)
        if current < retry_at:
            return True
        tick.state['blessing_focus_cleanup'] = attempts + 1, current + 900
        if attempts == 1:
            sent = controller_job(tick, 'post_click_key', ANDROID_BACK)
            message = '赠言弹窗仍在顶部，尝试一次安卓返回键'
            explain(tick, message if sent else f'{message}（输入失败）', cleanup=True)
            return sent
        # The marquee crosses the shifted pink X. The left gutter has no controls.
        explain(tick, '赠言弹窗位于顶部，点击左侧空白退出编辑', cleanup=True)
        return tick.click_area(BLANK_DISMISS_AREA, post_delay=900)

    tick.state.pop('blessing_focus_cleanup', None)
    if not tick.match(BlessingDialogUI.标题):
        return False
    close = tick.match(BlessingDialogUI.关闭)
    if close:
        explain(tick, '赠言弹窗位于中央，点击粉色叉关闭', cleanup=True)
        return close.click(post_delay=700)
    explain(tick, '中央赠言弹窗的粉色叉未识别到，点击左侧空白关闭', cleanup=True)
    return tick.click_area(BLANK_DISMISS_AREA, post_delay=900)


def only_selected(tick, markers, target):
    return bool(tick.match(markers[target])) and not any(
        tick.match(marker) for name, marker in markers.items() if name != target)


def select_challenge_tab(s, on_page, selected, area, name, *, page_timeout):
    for _ in range(2):
        if not (yield from wait_for(s, on_page, page_timeout)):
            raise TimeoutError(f'未确认可切换「{name}」的挑战页')
        if selected(s.tick):
            return
        if not s.tick.click_area(area):
            raise RuntimeError(f'「{name}」点击失败')
        yield CONTINUE
        if (yield from wait_for(s, lambda tick: on_page(tick) and selected(tick), 2500)):
            return
    raise TimeoutError(f'「{name}」未出现选中标记')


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

def _source():
    return GROUPS['结算']


class Outcome(Enum):
    NONE = 0
    BLOCKED = 1
    INTERMEDIATE = 2
    SUCCESS = 3
    FAILURE = 4


@lru_cache(maxsize=None)
def expand(name, stack=()):
    """Settlement names behind an alias or group. The table is static, so results are kept."""
    source = _source()
    name = source.DATA['aliases'].get(name, name)
    if name in stack:
        raise ValueError('settlement alias/group cycle')
    group = source.DATA['settlementGroups'].get(name)
    if group is not None:
        return tuple(child for member in group for child in expand(member, stack + (name,)))
    if name not in source.SETTLEMENTS:
        raise ValueError(f'未知结算: {name}')
    return (name,)


def record_defeat(tick, variant, hit):
    debug = getattr(getattr(tick, 'runtime', None), 'debug', None)
    if record := getattr(debug, 'record_defeat', None):
        record(tick.image, tick.context.task_name, variant, hit.box)


def _settlement_hit(tick, key):
    marker = locator('结算', key)
    if key == 'settlements/探索结算':
        prefilter = getattr(getattr(tick, 'runtime', None), 'template_miss', None)
        if prefilter is not None and prefilter(marker, tick.image):
            return None
    return tick.match(marker)


def settlement_blocked(tick):
    # The legacy central checkmark also matches battle effects. Use the invitation guard's button area.
    return any(tick.match(locator('bounty_invitation', '悬赏封印') if key == '悬赏封印'
                          else locator('结算', 'guards/' + key))
               for key in _source().DATA['exitGuards'])


def step(tick, *, success, failure=('失败结算通用',), intermediate=('胜利结算',), defeat_marker=None, choose=random.choice):
    for names, outcome in ((failure, Outcome.FAILURE), (success, Outcome.SUCCESS), (intermediate, Outcome.INTERMEDIATE)):
        for name in names:
            for variant in expand(name):
                hit = _settlement_hit(tick, 'settlements/' + variant)
                if not hit and defeat_marker is not None and variant == '失败结算通用':
                    hit = tick.match(defeat_marker)
                if not hit:
                    continue
                # 同屏弹窗必须拦住结算区域点击；global guards 负责实际处理。
                if settlement_blocked(tick):
                    return Outcome.BLOCKED
                if outcome is Outcome.FAILURE:
                    record_defeat(tick, variant, hit)
                action = _source().SETTLEMENTS[variant]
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


def withdraw(tick, state, *, post_delay=None):
    tick_state = getattr(tick, 'state', None)
    if state is Withdrawal.CONFIRM:
        if click(tick, 'battle_exit_dialog', '退出确认', post_delay=post_delay):
            if tick_state is not None:
                tick_state['withdraw_confirm_retry_at'] = now(tick) + 2500
            return Withdrawal.RESULT
        retry_at = tick_state.get('withdraw_return_retry_at', 0) if tick_state is not None else 0
        if tick_state is not None and now(tick) >= retry_at:
            ready = tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景'))
            if ready and click_any(tick, '返回', RETURNS, post_delay=post_delay):
                tick_state['withdraw_return_retry_at'] = now(tick) + 2500
    elif state is Withdrawal.RESULT:
        retry_at = tick_state.get('withdraw_confirm_retry_at', 0) if tick_state is not None else 0
        if tick_state is not None and now(tick) >= retry_at:
            if click(tick, 'battle_exit_dialog', '退出确认', post_delay=post_delay):
                tick_state['withdraw_confirm_retry_at'] = now(tick) + 2500
    elif state is Withdrawal.RETURN:
        if click(tick, 'battle_exit_dialog', '退出确认', post_delay=post_delay):
            if tick_state is not None:
                tick_state['withdraw_confirm_retry_at'] = now(tick) + 2500
            return Withdrawal.RESULT
        ready = tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景'))
        if ready and click_any(tick, '返回', RETURNS, post_delay=post_delay):
            if tick_state is not None:
                tick_state['withdraw_return_retry_at'] = now(tick) + 2500
            return Withdrawal.CONFIRM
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
                           area or getattr(namespace(group), 'CLICK_AREAS', {}).get(key) or hit.box, limit)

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
                hit = _settlement_hit(tick, key)
                if not hit:
                    continue
                if settlement_blocked(tick):
                    return Outcome.BLOCKED
                if outcome is Outcome.FAILURE:
                    record_defeat(tick, variant, hit)
                action = _source().SETTLEMENTS[variant]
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
    if state is Withdrawal.CONFIRM:
        if tick.match(locator('battle_exit_dialog', '退出确认')):
            if gate.click(tick, 'battle_exit_dialog', '退出确认'):
                return Withdrawal.RESULT
            return state
        if tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景')):
            for key in RETURNS:
                if tick.match(locator('返回', key)):
                    gate.click(tick, '返回', key)
                    return state
    elif state is Withdrawal.RETURN:
        if tick.match(locator('battle_exit_dialog', '退出确认')):
            if gate.click(tick, 'battle_exit_dialog', '退出确认'):
                return Withdrawal.RESULT
            return state
        if not (tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景'))):
            return state
        for key in RETURNS:
            if tick.match(locator('返回', key)):
                if gate.click(tick, '返回', key):
                    return Withdrawal.CONFIRM
                return state
    return state


# ── 标记 ────────────────────────────────────────────────────────
# Optional, once per battle; never scan bars when disabled. UNVERIFIED markers.

class Marking:
    def __init__(self, enabled, position):
        self.enabled = enabled
        self.position = position
        self.attempts = 0
        self.empty_scans = 0
        self.next_at = 0
        self.previous = ()
        self.done = False

    def step(self, tick):
        if not self.enabled or self.done or self.attempts >= 3 or self.empty_scans >= 10 or now(tick) < self.next_at:
            return False
        region = mark_region(boxes(tick.match(BloodUI.bars)), self.position)
        current = (region,) if region else ()
        target = steady_box(self.previous, current)
        self.previous = current
        self.next_at = now(tick) + 1200
        if not current:
            self.empty_scans += 1
            return False
        self.attempts += 1
        if target:
            tick.click_area(target)
            self.done = True
            return True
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
        open_started = now(session.tick)
        while not any(session.tick.match(mark) for mark in markers):
            if now(session.tick) - open_started > timeout:
                raise TimeoutError('未确认加成面板打开')
            if click_any(session.tick, '加成管理', BUFF_ENTRIES):
                yield CONTINUE
                if (yield from wait_for(session, lambda tick: any(tick.match(mark) for mark in markers), min(3000, timeout))):
                    break
            else:
                yield CONTINUE

    def locate_rows(tick):
        found_rows = set()
        for name in names:
            hits = [tick.match(locator('加成管理', key)) for key in LABELS[name]]
            found = False
            for hit in hits:
                if not hit or hit.box is None:
                    continue
                center = hit.box[1] + hit.box[3] / 2
                row = next((i for i, (lo, hi, _) in enumerate(ROWS) if lo <= center <= hi), None)
                if row is None:
                    raise RuntimeError(f'加成行坐标超出已知范围: {name} {hit.box}')
                found = True
                found_rows.add(row)
            if not found:
                return None, name
        return found_rows, ''

    rows = None
    missing_name = ''
    scan_started = now(session.tick)
    while now(session.tick) - scan_started <= min(2500, timeout):
        rows, missing_name = locate_rows(session.tick)
        if rows is not None:
            break
        yield CONTINUE
    if rows is None:
        raise RuntimeError(f'加成面板未找到指定加成: {missing_name}')
    for index in sorted(rows):
        desired = getattr(BuffRowsUI, f'{"ON" if enabled else "OFF"}_{index}')
        opposite = getattr(BuffRowsUI, f'{"OFF" if enabled else "ON"}_{index}')
        yield from session.wait_any(desired, opposite, timeout=timeout)
        if not session.tick.match(desired):
            toggle_started = now(session.tick)
            while not session.tick.match(desired):
                if now(session.tick) - toggle_started > timeout:
                    raise TimeoutError('未确认加成状态切换')
                if not session.tick.click_area(ROWS[index][2]):
                    raise RuntimeError('加成切换点击失败')
                yield CONTINUE
                if (yield from wait_for(session, lambda tick: bool(tick.match(desired)), min(3000, timeout))):
                    break
    close_started = now(session.tick)
    while True:
        if not session.tick.click_area(CLOSE):
            raise RuntimeError('加成面板关闭失败')
        yield CONTINUE
        if (yield from wait_for(session, lambda tick: not any(tick.match(marker) for marker in markers), min(3000, timeout))):
            break
        if now(session.tick) - close_started >= timeout:
            raise TimeoutError('未确认加成面板已关闭')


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
    open_attempts = 0
    clear_frames = 0
    while now(s.tick) - started < timeout:
        if not opened:
            if not click(s.tick, group, entry):
                return False
            opened = True
            open_attempts += 1
            yield CONTINUE
            continue
        if click(s.tick, group, '获得奖励'):
            claimed = True
            clear_frames = 0
            yield CONTINUE
            continue
        if click(s.tick, group, '分享二维码'):
            clear_frames = 0
            yield CONTINUE
            continue
        if any_hit(s.tick, group, ('分享微信', '分享微信页')):
            clear_frames = 0
            if claimed or not any_hit(s.tick, group, ('分享首次',)) or attempts >= 3:
                click(s.tick, group, '分享微信页')
                yield CONTINUE
                if not any_hit(s.tick, group, ('分享微信', '分享微信页')):
                    return claimed
            elif click(s.tick, group, '分享微信'):
                attempts += 1
                yield from s.sleep(1000)
        elif claimed:
            clear_frames += 1
            if clear_frames >= 2:
                return True
        elif open_attempts < 3 and now(s.tick) - started >= open_attempts * 2500 and click(s.tick, group, entry):
            open_attempts += 1
        yield CONTINUE
    raise TimeoutError(f'{group}: share did not return')
