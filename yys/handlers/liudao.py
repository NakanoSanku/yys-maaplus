"""六道之门·月之海：判断规则、运行状态、各画面处理和主循环。"""

import random
from dataclasses import dataclass, field
from enum import auto, Enum
from maaplus import CONTINUE, DONE
from ..dungeon_choices import SIX_PATHS_DEFAULT_LOW_RATING_LIMIT
from ..logic import explain
from ..navigation import Scene, navigate_six_paths, other_six_paths_lobby
from ..steps import InputGate, now, region_box, resumed, round_boundary, withdraw_stable, Withdrawal
from ..ui import any_hit, click, locator
from ..ui.screens.liudao.liudao_abandon_confirm import LiudaoAbandonConfirmUI
from ..ui.screens.liudao.liudao_map import LiudaoMapUI
from ..ui.screens.liudao.liudao_mystic import LiudaoMysticUI
from .six_paths_souls import equip_six_paths_souls


# ── 判断规则 ────────────────────────────────────────────────────
# 六道之门·月之海（Auto.js 六道椒图.js）的纯决策：柔风抱暖路线、岛屿优先级、首领与评分。
#
# 旧版用「柔风选择次数」表示柔风抱暖的等级（开局即 1 级）；4 级以上才挑战首领。

MAX_REFRESHES = 3          # 每次奖励界面最多刷新 3 次
REFRESH_COST = 50          # 每次刷新 50 金币
SHOP_PRICE = 300           # 宁息之屿购买柔风 300 金币
BOSS_LEVEL = 4             # 柔风 4 级才打首领，否则放弃试炼
MAX_BOSS_ATTEMPTS = 2      # 首领战斗超时最多重打 2 次

# 旧版 岛屿选择：柔风不足 4 级优先鏖战路线，达到 4 级优先速通。
ISLANDS_GROWING = ('神秘', '鏖战', '星之屿', '宁息', '混沌')
ISLANDS_RUSH = ('星之屿', '神秘', '宁息', '鏖战', '混沌')


def island_priority(level):
    return ISLANDS_RUSH if level >= BOSS_LEVEL else ISLANDS_GROWING


@dataclass(frozen=True)
class RewardView:
    """What the 万相之赐/刷新 reward page shows on one screenshot."""
    rufeng_slot: int | None   # 1..3 when 柔风抱暖 is offered in that slot
    rufeng_any: bool          # legacy 柔风四: 柔风 visible anywhere in the row
    refresh: bool             # 刷新 button visible (still on the reward page)
    reminder: bool            # 不再提醒 popup visible


@dataclass(frozen=True)
class RouteState:
    level: int
    refreshes: int
    coins: int
    star_visits: int
    elite: bool
    midway_refresh: bool


class RewardAction(Enum):
    REFRESH = 'refresh'
    PICK = 'pick_rufeng'
    FALLBACK = 'fallback'
    WAIT = 'wait'


def should_refresh(view, state):
    """Auto.js 选择技能/是否需要刷新."""
    if view.rufeng_any or state.level >= 4 or state.refreshes >= MAX_REFRESHES:
        return False
    if state.coins < REFRESH_COST or view.reminder:
        return False
    return state.star_visits >= 2 or (state.elite and state.coins > 300) or state.midway_refresh


def reward_action(view, state):
    """Auto.js 选择技能: refresh, take 柔风, else 万相之赐 when it no longer pays to wait."""
    if should_refresh(view, state):
        return RewardAction.REFRESH
    if view.rufeng_slot is not None:
        return RewardAction.PICK
    if view.refresh and not view.rufeng_any:
        if state.level > 4 or state.refreshes >= MAX_REFRESHES or not should_refresh(view, state):
            return RewardAction.FALLBACK
    return RewardAction.WAIT


class BossAction(Enum):
    CHALLENGE = 'challenge'
    GIVE_UP = 'give_up'


def boss_action(level, attempts):
    if level >= BOSS_LEVEL and attempts < MAX_BOSS_ATTEMPTS:
        return BossAction.CHALLENGE
    return BossAction.GIVE_UP


@dataclass(frozen=True)
class Rating:
    counted: bool       # 获得「极」: counts towards times
    low_streak: int
    stop: bool          # leave the dungeon and stop after this settlement


def settle(rating_ji, low_streak, already_low=False, *, limit=SIX_PATHS_DEFAULT_LOW_RATING_LIMIT):
    """Only 极 counts toward the target. Consecutive low ratings have their own limit.

    already_low: this round was already recorded as low (give up / abandoned battle).
    """
    if rating_ji:
        return Rating(True, 0, False)
    streak = low_streak if already_low else low_streak + 1
    return Rating(False, streak, streak >= limit)


def next_low_streak(low_streak, *, limit=SIX_PATHS_DEFAULT_LOW_RATING_LIMIT):
    """A give-up or abandoned battle records one low rating for the round."""
    rating = settle(False, low_streak, limit=limit)
    return rating.low_streak, rating.stop


# ── 共用 ────────────────────────────────────────────────────────
# Identical 六道 settlement/chest/prompt policies, with caller-owned recognition/input.

def finish_rating(run, rating_ji, tick=None):
    rating = settle(rating_ji, run.low_streak, already_low=run.round.low_recorded, limit=run.low_rating_limit)
    run.settlements += 1
    run.low_streak = rating.low_streak
    run.stop_pending |= rating.stop
    run.completed += int(rating.counted)
    if tick is not None:
        run.since = now(tick)
        if not rating.counted:
            explain(tick, f'第 {run.settlements} 轮未获「极」评分，连续 {rating.low_streak} 轮',
                    level='WARNING', low_streak=rating.low_streak, settlements=run.settlements)
    run.reset_round()
    run.boundary_pending = True


def chest(tick, run, settings, hit, press, *, eligible=True):
    if not hit(tick, '双倍宝箱使用'):
        return False
    use = eligible and settings.double_chest and not run.round.abandoned
    press(tick, '双倍宝箱使用' if use else '双倍宝箱取消')
    run.round.boss_entering = False
    run.round.boss_started = None
    run.round.boss_attempts = 0
    return True


def in_battle(tick):
    return any_hit(tick, 'battle', ('准备_检测在战斗场景', '自动战斗_战斗界面鬼火8'))


# ── 运行状态 ────────────────────────────────────────────────────
# Explicit state for 六道之门·月之海: per-round route state and per-run counters.

class Mystic(Enum):
    """神秘之屿 仿造 sequence (Auto.js 神秘之屿): pick 柔风, confirm copy, then confirm."""
    START = auto()
    COPY = auto()
    CONFIRM = auto()
    CLOSE = auto()


class ShopPurchase(Enum):
    AVAILABLE = auto()
    WAIT_DIALOG = auto()
    WAIT_RESULT = auto()
    FINISHED = auto()


@dataclass
class Round:
    """Auto.js 创建局内状态: reset after every settlement."""
    level: int = 1                # 柔风抱暖 level; the opening pick gives level 1
    refreshes: int = 0
    coins: int = 0
    star_visits: int = 0
    elite: bool = False
    opened: bool = False          # this round was started here (开启), not resumed midway
    resumed: bool = False         # 椒图继续 clicked: level must be read from 备战
    skill_checked: bool = False
    midway_refresh: bool = False
    boss_attempts: int = 0
    boss_entering: bool = False
    boss_started: float | None = None
    boss_reclick_at: float = 0
    boss_entry_clicks: int = 0
    boss_abandon_button: str | None = None  # last input in the low-level boss exit
    abandoned: bool = False       # 放弃试炼/放弃前行: double chest is cancelled
    low_recorded: bool = False
    settled: bool = False         # 结算获得奖励 dismissed; waiting for 六道通关结算
    rating_ji: bool = False
    normal_chosen: bool = False   # 普通 picked on the current battle island
    skip_pending: bool = False    # 开局跳过 clicked; next tick clicks the skip region
    reminder_pending: bool = False
    pick_pending: tuple[int, float] | None = None   # (slot, clicked_at)
    resume_next: float = 0
    island_next: float = 0
    island_exit_pending: bool = False
    shop_purchase: ShopPurchase = ShopPurchase.AVAILABLE
    shop_deadline: float = 0
    small_battle_reclick_at: float = 0
    prep_next: float = 0
    level_verified: bool = False  # level re-read from 备战 before giving up on the boss
    mystic: Mystic = Mystic.START
    withdrawal: Withdrawal = Withdrawal.RETURN

    def route(self):
        return RouteState(self.level, self.refreshes, self.coins, self.star_visits,
                          self.elite, self.midway_refresh)


@dataclass
class Run:
    """Auto.js module-level counters: they survive settlements."""
    completed: int = 0            # rounds rated 极
    settlements: int = 0
    give_ups: int = 0
    low_streak: int = 0
    stop_pending: bool = False    # finish the current settlement before leaving
    finishing: bool = False
    finish_reason: str = ''
    locks: dict = field(default_factory=lambda: {'small': False, 'elite': False, 'boss': False})
    round: Round = field(default_factory=Round)
    gate: InputGate = field(default_factory=InputGate)
    phase: str = 'RECOGNIZE_PAGE'
    low_rating_limit: int = SIX_PATHS_DEFAULT_LOW_RATING_LIMIT
    souls_ready: bool = False
    soul_script: object = None
    since: float = 0
    yielded: bool = False
    boundary_pending: bool = False
    returning_to_lobby: bool = False
    suspended_seconds_at_boundary: float = 0

    @property
    def low_rating_reason(self):
        return f'连续 {self.low_streak} 局未达「极」评分，已达到设置的停止上限'

    def reset_round(self):
        self.round = Round()
        self.gate.reset()

    def resume(self, tick):
        if self.yielded and self.suspended_seconds_at_boundary != tick.context.excluded_seconds:
            # A cut-in can equip a different set of souls before the next trial.
            self.souls_ready = False
        resumed(self, tick)


def between_rounds(tick, run, spec, navigator, *, continue_key):
    """Hold the next trial until the settled lobby is visible, then yield once."""
    if not (run.boundary_pending or run.returning_to_lobby):
        return None
    if tick.match(LiudaoMapUI.场景加载):
        return CONTINUE
    at_lobby = (navigator.detect(tick) is spec.scene if navigator is not None
                else tick.match(locator(spec.group, '攻略')))
    if not at_lobby:
        if run.returning_to_lobby:
            run.phase = 'ENTRY'
            navigate_six_paths(tick, navigator, spec.scene)
        return CONTINUE
    if run.returning_to_lobby:
        run.returning_to_lobby = False
        return None
    if tick.match(locator(spec.group, continue_key)):
        return CONTINUE  # The lobby can also hold a paid trial after a temporary exit.
    run.boundary_pending = False
    run.returning_to_lobby = navigator is not None and spec.preemptible
    run.suspended_seconds_at_boundary = tick.context.excluded_seconds
    return round_boundary(run, spec)


# ── 各画面处理 ──────────────────────────────────────────────────
# One step per 月之海 screen. Each returns True when it handled this tick (at most one input).
#
# Ported from Auto.js 六道椒图.js; the legacy function each step mirrors is named in its
# docstring. Legacy blocking waits become per-tick checks against the round state.

GROUP = '六道椒图'
SKIP_ANIMATION = (686, 398, 797, 440)
REWARD_SLOTS = {1: (163, 578, 274, 613), 2: (436, 576, 546, 615), 3: (709, 577, 825, 617)}
REWARD_SKILLS = ('柔风一', '柔风二', '柔风三')
REWARD_FALLBACK = (1032, 583, 1144, 620)       # 万相之赐
GIVE_UP_CANCEL = (1091, 294, 1233, 434)        # 放弃试炼 confirm on the island map: cancel
MYSTIC_CLOSE = (1024, 450, 1185, 588)
SHOP_OFFSET = (-51, -35, -54, 59)              # 商店柔风 hit -> its buy button
LEVEL_KEYS = ('一级柔风', '二级柔风', '三级柔风', '四级柔风', '伍级柔风')
PICK_CONFIRM_MS = 2500
ISLAND_RECLICK_MS = 1200
ISLAND_POLL_MS = 50
SHOP_DIALOG_MS = 3500
SHOP_RESULT_MS = 8000
SMALL_BATTLE_RECLICK_MS = 1000
BOSS_RECLICK_MS = 3000
BOSS_ENTRY_MAX_CLICKS = 3
BOSS_ABANDON_CONFIRM = ('确定', '放弃前行确认')
TRANSITION_POLL_MS = 150
TRANSITION_CLICK_POST_MS = 100


def hit(tick, key):
    return tick.match(locator(GROUP, key))


def press(tick, key, *, post_delay=None):
    return click(tick, GROUP, key, post_delay=post_delay)


def area(tick, region, *, post_delay=None):
    return bool(tick.click_area(region_box(region), post_delay=post_delay))


def island_selection(tick):
    return any_hit(tick, GROUP, ('唤息', '唤息一'))


def leave_island(tick, r, button):
    if not press(tick, button, post_delay=TRANSITION_CLICK_POST_MS):
        return False
    r.island_exit_pending = True
    return True


def overlays(tick, run, settings):
    """Popups the legacy main loop checks every pass, independent of the current island."""
    r = run.round
    if any_hit(tick, GROUP, ('御魂满', '御魂不全')):
        raise RuntimeError('六道椒图：御魂满或御魂不全，停止')
    if r.reminder_pending and r.boss_abandon_button is None and press(tick, '确定'):
        r.reminder_pending = False
        return True
    if hit(tick, '购买万相赐福'):
        # 购买万相赐福 prompt: tick 不再提醒, then 取消 (never buy).
        return press(tick, '不再提醒') or press(tick, '取消')
    if press(tick, '不再提醒'):
        r.reminder_pending = True
        return True
    if r.boss_abandon_button is None and abandon_battle(tick, run):
        return True
    if press(tick, '跳过动画'):
        return True
    if hit(tick, '双倍宝箱使用'):
        return chest(tick, run, settings, hit, press)
    for key, coins in (('一百奖励', 100), ('一百五奖励', 150)):
        if press(tick, key):
            confirm_reward_pick(r)
            r.island_next = 0
            r.coins += coins
            r.boss_started = None
            r.boss_attempts = 0
            return True
    if hit(tick, '召唤'):
        return press(tick, '取消')
    return False


def abandon_battle(tick, run):
    """Auto.js 处理战斗失败放弃前行."""
    r = run.round
    if press(tick, '放弃前行'):
        r.abandoned = True
        r.boss_started = None
        return True
    if hit(tick, '放弃弹窗') and press(tick, '放弃前行确认'):
        r.abandoned = True
        r.boss_started = None
        r.boss_attempts = 0
        record_low(run)
        run.give_ups += 1
        return True
    return False


def record_low(run):
    if run.round.low_recorded:
        return
    run.round.low_recorded = True
    run.low_streak, stop = next_low_streak(run.low_streak, limit=run.low_rating_limit)
    run.stop_pending = run.stop_pending or stop


def settlement(tick, run):
    """Auto.js 结算获得奖励 -> 御神升级 -> 六道通关结算 (rating 极 decides the count)."""
    from ..steps import Outcome, step
    r = run.round
    if press(tick, '结算获得奖励'):
        confirm_reward_pick(r)
        r.settled = True
        r.boss_started = None
        return True
    if not r.settled:
        return False
    if press(tick, '御神升级'):
        return True
    r.rating_ji = r.rating_ji or bool(hit(tick, '六道评分极'))
    if step(tick, success=('六道通关结算',), failure=(), intermediate=()) is not Outcome.SUCCESS:
        return False
    finish_rating(run, r.rating_ji, tick)
    if r.rating_ji:
        explain(tick, f'第 {run.settlements} 轮获得「极」评分')
    return True


def confirm_reward_pick(r):
    if r.pick_pending is not None:
        r.level += 1
        r.refreshes = 0
        r.pick_pending = None


def reward(tick, run):
    """Auto.js 选择技能: refresh for 柔风抱暖, pick it, or take 万相之赐."""
    r = run.round
    if not hit(tick, '万相之赐'):
        return False
    refresh = bool(hit(tick, '刷新'))
    if r.pick_pending:
        slot, clicked_at = r.pick_pending
        if hit(tick, REWARD_SKILLS[slot - 1]):
            if now(tick) - clicked_at < PICK_CONFIRM_MS:
                return False
            r.pick_pending = None  # The selected card is still available, so retry it.
        elif refresh or any_hit(tick, GROUP, REWARD_SKILLS):
            confirm_reward_pick(r)  # A second reward page can follow an elite battle.
        else:
            return False  # Let the transition finish before interpreting the missing card.
    slot = next((index for index, key in enumerate(REWARD_SKILLS, 1) if hit(tick, key)), None)
    view = RewardView(rufeng_slot=slot, rufeng_any=slot is not None or bool(hit(tick, '柔风四')),
                      refresh=refresh, reminder=bool(hit(tick, '不再提醒')))
    action = reward_action(view, r.route())
    if action is RewardAction.REFRESH and press(tick, '刷新', post_delay=TRANSITION_CLICK_POST_MS):
        r.refreshes += 1
        r.coins -= REFRESH_COST
        explain(tick, f'刷新技能奖励（{r.refreshes}/{MAX_REFRESHES}）')
        return True
    if action is RewardAction.PICK and area(tick, REWARD_SLOTS[slot], post_delay=TRANSITION_CLICK_POST_MS):
        r.pick_pending = (slot, now(tick))
        explain(tick, '已选择柔风抱暖')
        return True
    if action is RewardAction.FALLBACK and area(tick, REWARD_FALLBACK, post_delay=TRANSITION_CLICK_POST_MS):
        r.refreshes = 0   # an elite clear can offer a second, independent reward page
        explain(tick, '已选择万相之赐')
        return True
    return False


def boss_timeout(tick, run, settings, *, active_battle=None):
    """Auto.js: a boss battle running past the timeout is withdrawn and retried (max 2)."""
    r = run.round
    if r.boss_entering and (in_battle(tick) if active_battle is None else active_battle):
        r.boss_entering = False
        r.boss_started = now(tick)
        r.boss_reclick_at = 0
        r.boss_entry_clicks = 0
        run.gate.reset()
    if not (settings.boss_timeout and r.boss_started is not None):
        return False
    if now(tick) - r.boss_started < settings.boss_timeout_ms:
        return False
    before = r.withdrawal
    r.withdrawal = withdraw_stable(tick, r.withdrawal, run.gate)
    if r.withdrawal is Withdrawal.RESULT:
        r.boss_attempts += 1
        r.boss_started = None
        r.withdrawal = Withdrawal.RETURN
        run.gate.reset()
        explain(tick, f'第 {run.settlements + 1} 轮首领战第 {r.boss_attempts} 次超时，已点击退出确认',
                level='WARNING', attempts=r.boss_attempts)
    return r.withdrawal is not before


def entry(tick):
    """From the explore bar: 六道之门 -> 月之海 (Auto.js main loop, first two checks)."""
    return press(tick, '六道椒图入口') or press(tick, '六道副本进入')


def opening(tick, run):
    """Auto.js 开局函数: 开启/确定/继续, skip the intro, take the opening 柔风抱暖."""
    r = run.round
    if r.skip_pending:
        r.skip_pending = False
        return area(tick, SKIP_ANIMATION)
    if not hit(tick, '确定'):
        for key in ('椒图开启', '椒图确定一', '椒图开启一'):
            if press(tick, key):
                r.opened = True
                r.resumed = False
                r.skill_checked = False
                r.midway_refresh = False
                return True
        if now(tick) >= r.resume_next and press(tick, '椒图继续'):
            r.resumed = True
            r.resume_next = now(tick) + random.randint(3000, 5000)
            return True
    if press(tick, '开局跳过'):
        r.skip_pending = True
        return True
    return press(tick, '开局柔风', post_delay=TRANSITION_CLICK_POST_MS)


def midway(tick, run):
    """Auto.js 处理中途进入逻辑: read the 柔风 level from 备战 after resuming a round."""
    r = run.round
    if r.skill_checked or (r.opened and not r.resumed):
        return False
    for level, key in enumerate(LEVEL_KEYS, 1):
        if hit(tick, key):
            r.level = level
            if r.pick_pending:
                r.pick_pending = None  # The displayed level already accounts for the reward.
                r.refreshes = 0
            r.skill_checked = True
            r.resumed = False
            r.midway_refresh = True
            return press(tick, '退出')
    if hit(tick, '备战界面'):
        # Auto.js clicks 备战界面 (its click area is the first skill icon) to open the skill
        # detail, where the 柔风 level badge is read.
        if now(tick) >= r.prep_next:
            r.prep_next = now(tick) + 1500
            return press(tick, '备战界面')
        return True
    if any_hit(tick, GROUP, ('召唤', '是否购买', '确定')):
        return False
    if hit(tick, '备战按钮'):
        return press(tick, '备战按钮')
    return False


def island_hit(tick, name):
    return (hit(tick, f'{name}_图色') if name != '混沌' else None) or hit(tick, name)


def select_island(tick, run):
    """Auto.js 岛屿选择 with the level-dependent priority."""
    r = run.round
    if not (r.opened or r.skill_checked) or r.resumed or not island_selection(tick):
        return False
    if hit(tick, '首领界面') or any_hit(tick, GROUP, ('确定', '召唤', '是否购买')):
        return False
    if hit(tick, '放弃试炼'):
        return area(tick, GIVE_UP_CANCEL)
    confirm_reward_pick(r)
    if now(tick) < r.island_next:
        return False
    for selected in island_priority(r.level):
        target = island_hit(tick, selected)
        if target:
            break
    else:
        return False
    if not target.click(pre_delay=0, post_delay=TRANSITION_CLICK_POST_MS):
        return False
    island = selected if selected == '星之屿' else f'{selected}之屿'
    explain(tick, f'选择{island}（柔风抱暖 {r.level} 级）', island=selected, skill_level=r.level)
    r.island_next = now(tick) + ISLAND_RECLICK_MS
    r.shop_purchase = ShopPurchase.AVAILABLE
    r.elite = False
    r.normal_chosen = False
    r.small_battle_reclick_at = 0
    r.mystic = Mystic.START
    return True


def lock(tick, run, kind, unlocked, locked):
    if run.locks[kind]:
        return False
    if hit(tick, locked):
        run.locks[kind] = True
        return False
    if press(tick, unlocked):
        run.locks[kind] = True
        return True
    return False


def challenge_small(tick, run, kind):
    if lock(tick, run, kind, '阵容解锁', '阵容上锁'):
        return True
    if not run.locks[kind] or not press(tick, '挑战小怪', post_delay=TRANSITION_CLICK_POST_MS):
        return False
    run.round.small_battle_reclick_at = now(tick) + SMALL_BATTLE_RECLICK_MS
    run.round.elite = kind == 'elite'
    return True


def battle_island(tick, run):
    """Auto.js 战斗函数: 鏖战之屿 / 星之屿, normal monster."""
    r = run.round
    if now(tick) < r.small_battle_reclick_at or not any_hit(tick, GROUP, ('鏖战之屿', '星之屿一')):
        return False
    if (hit(tick, '星之屿一') and not r.normal_chosen
            and press(tick, '普通一', post_delay=TRANSITION_CLICK_POST_MS)):
        r.normal_chosen = True
        r.star_visits += 1
        return True
    if not hit(tick, '挑战小怪') and press(tick, '普通', post_delay=TRANSITION_CLICK_POST_MS):
        r.normal_chosen = True
        return True
    return challenge_small(tick, run, 'small')


def chaos_island(tick, run):
    """Auto.js 混沌函数: leave a conversion event, or fight the elite."""
    r = run.round
    if now(tick) < r.small_battle_reclick_at or not hit(tick, '混沌之屿'):
        return False
    if press(tick, '确定'):
        return True
    if leave_island(tick, r, '混沌离开'):
        return True
    if not hit(tick, '挑战小怪') and press(tick, '精英', post_delay=TRANSITION_CLICK_POST_MS):
        return True
    return challenge_small(tick, run, 'elite')


def rest_island(tick, run):
    """Auto.js 宁息之屿函数: buy 柔风抱暖 for 300 coins when affordable, then leave."""
    r = run.round
    shop = hit(tick, '宁息之屿')
    dialog = hit(tick, '是否购买')
    if not shop and not (dialog and r.shop_purchase in (ShopPurchase.WAIT_DIALOG, ShopPurchase.WAIT_RESULT)):
        return False
    if r.shop_purchase is ShopPurchase.WAIT_RESULT:
        if dialog or hit(tick, '确定') or not hit(tick, '离开'):
            if now(tick) >= r.shop_deadline:
                raise TimeoutError('六道椒图：宁息之屿的购买确认页未完成，停止等待')
            return False
        r.coins -= SHOP_PRICE
        r.level = min(len(LEVEL_KEYS), r.level + 1)
        r.shop_purchase = ShopPurchase.FINISHED
        explain(tick, f'已购买柔风抱暖，升至 {r.level} 级', skill_level=r.level, coins=r.coins)
        return leave_island(tick, r, '离开')
    if r.shop_purchase is ShopPurchase.FINISHED:
        return leave_island(tick, r, '离开') if not dialog else False
    can_buy = r.coins >= SHOP_PRICE and r.level < len(LEVEL_KEYS)
    if dialog:
        if not can_buy:
            if not press(tick, '取消', post_delay=TRANSITION_CLICK_POST_MS):
                return False
            r.shop_purchase = ShopPurchase.FINISHED
            return True
        if not press(tick, '确定', post_delay=TRANSITION_CLICK_POST_MS):
            return False
        r.shop_purchase = ShopPurchase.WAIT_RESULT
        r.shop_deadline = now(tick) + SHOP_RESULT_MS
        return True
    if r.shop_purchase is ShopPurchase.WAIT_DIALOG:
        if now(tick) < r.shop_deadline:
            return False
        r.shop_purchase = ShopPurchase.FINISHED
        explain(tick, '宁息之屿未出现购买确认，离开商店', level='WARNING')
        return leave_island(tick, r, '离开')
    item = hit(tick, '商店柔风') if can_buy else None
    if item and item.box:
        x, y, width, height = item.box
        left, top, right, bottom = SHOP_OFFSET
        if tick.click_area((x + left, y + top, width + right - left, height + bottom - top),
                           post_delay=TRANSITION_CLICK_POST_MS):
            r.shop_purchase = ShopPurchase.WAIT_DIALOG
            r.shop_deadline = now(tick) + SHOP_DIALOG_MS
            explain(tick, f'宁息之屿购买柔风抱暖，等待确认（{SHOP_PRICE} 金币）')
            return True
        return False
    return press(tick, '取消') or leave_island(tick, r, '离开')


def mystic_island(tick, run):
    """Auto.js 神秘之屿: copy 柔风抱暖 (仿造) until level 5; leave conversions."""
    r = run.round
    if not hit(tick, '神秘一'):
        return False
    if r.level > 4 or hit(tick, '五级柔风'):
        return leave_island(tick, r, '退出')
    if hit(tick, '转换') and not hit(tick, '确定'):
        return leave_island(tick, r, '退出')
    if press(tick, '确定', post_delay=TRANSITION_CLICK_POST_MS):
        r.mystic = Mystic.CLOSE
        return True
    if r.mystic is Mystic.COPY and press(tick, '仿造一', post_delay=TRANSITION_CLICK_POST_MS):
        r.mystic = Mystic.CONFIRM
        return True
    if hit(tick, '仿造') and press(tick, '仿造柔风', post_delay=TRANSITION_CLICK_POST_MS):
        r.mystic = Mystic.COPY
        return True
    return False


def abandon_trial(tick, run):
    """The two abandon popups can hide the boss page markers."""
    r = run.round
    last_button = r.boss_abandon_button
    if tick.match(LiudaoAbandonConfirmUI.试炼确认标题):
        button = '确定'
    elif hit(tick, '放弃弹窗'):
        button = '放弃前行确认'
    elif last_button not in BOSS_ABANDON_CONFIRM and hit(tick, '放弃试炼'):
        button = '放弃试炼'
    elif (last_button in (None, '退出') and hit(tick, '首领界面')
          and not any_hit(tick, GROUP, ('确定', '召唤', '是否购买'))):
        button = '退出'
    else:
        return False

    if button == last_button and now(tick) < r.boss_reclick_at:
        return False
    if not press(tick, button, post_delay=TRANSITION_CLICK_POST_MS):
        return False
    r.boss_abandon_button = button
    r.boss_reclick_at = now(tick) + BOSS_RECLICK_MS
    if button in BOSS_ABANDON_CONFIRM and not r.abandoned:
        r.abandoned = True
        r.boss_started = None
        run.give_ups += 1
        record_low(run)
    return True


def boss(tick, run):
    """Auto.js 挑战首领 / 放弃试炼."""
    r = run.round
    if r.resumed or not (r.opened or r.skill_checked) or not hit(tick, '首领界面'):
        return False
    if boss_action(r.level, r.boss_attempts) is BossAction.CHALLENGE:
        waiting = now(tick) < r.boss_reclick_at
        if (r.boss_entering and waiting) or any_hit(tick, GROUP, ('确定', '召唤', '是否购买')):
            return False
        if not hit(tick, '首领阵容上锁'):
            if waiting or not press(tick, '首领阵容解锁'):
                return False
            r.boss_reclick_at = now(tick) + BOSS_RECLICK_MS
            return True
        run.locks['boss'] = True
        if not hit(tick, '首领挑战'):
            return False
        if r.boss_entry_clicks >= BOSS_ENTRY_MAX_CLICKS:
            raise TimeoutError(f'六道椒图：点击首领挑战 {BOSS_ENTRY_MAX_CLICKS} 次后仍停在挑战页')
        if not press(tick, '首领挑战'):
            return False
        r.boss_entering = True
        r.boss_reclick_at = now(tick) + BOSS_RECLICK_MS
        r.boss_entry_clicks += 1
        if r.boss_entry_clicks == 1:
            explain(tick, f'第 {run.settlements + 1} 轮挑战首领（柔风抱暖 {r.level} 级）')
        return True
    if r.level < BOSS_LEVEL and not r.level_verified:
        # Live 2026-11-14: the counted level said < 4 while the real 柔风 was Lv.5 (upgrades
        # also arrive through 万相之赐 and other events the legacy counter never saw).
        # Read the real level from 备战 before giving up; midway() does the reading.
        r.level_verified = True
        if hit(tick, '备战按钮'):
            r.skill_checked = False
            r.resumed = True
            return press(tick, '备战按钮')
    return abandon_trial(tick, run)


def leave(tick):
    """Auto.js 退出六道椒图返回探索主界面: top-left back until the explore page shows."""
    if hit(tick, '探索主界面加成'):
        return None
    if hit(tick, '攻略'):
        return press(tick, '左上角返回', post_delay=TRANSITION_CLICK_POST_MS)
    return False


# ── 主循环 ──────────────────────────────────────────────────────

ISLAND_PAGES = (
    ('BOSS', ('首领界面',), boss),
    ('SELECT_ISLAND', ('唤息', '唤息一'), select_island),
    ('BATTLE_ISLAND', ('鏖战之屿', '星之屿一'), battle_island),
    ('REST_ISLAND', ('宁息之屿',), rest_island),
    ('CHAOS_ISLAND', ('混沌之屿',), chaos_island),
    ('MYSTIC_ISLAND', ('神秘一',), mystic_island),
)


class LiudaoHandler:
    def __init__(self, spec, settings, navigator=None):
        self.spec = spec
        self.settings = settings
        self.navigator = navigator
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    @property
    def current_phase(self):
        return f'LIUDAO_{self.last_run.phase}' if self.last_run else None

    def __call__(self, tick):
        if 'liudao' not in tick.state:
            tick.state['liudao'] = Run(low_rating_limit=self.settings.low_rating_limit, since=now(tick))
        run = tick.state['liudao']
        self.last_run = run
        run.resume(tick)
        handoff = between_rounds(tick, run, self.spec, self.navigator, continue_key='椒图继续')
        if handoff is not None:
            return self.progress(tick, False, expedite=True) if handoff is CONTINUE else handoff
        if tick.match(LiudaoMapUI.场景加载):
            return self.progress(tick, False, expedite=True)
        if run.finishing:
            run.phase = 'LEAVE'
            if navigate_six_paths(tick, self.navigator, Scene.EXPLORE):
                return self.progress(tick, False, expedite=True)
            left = leave(tick)
            if left is None:
                return DONE
            return self.progress(tick, left, expedite=True)
        if run.completed >= self.settings.times:
            return self.finish(run, 'requested 极 clears reached')
        if run.stop_pending and not run.round.low_recorded:
            return self.finish(run, run.low_rating_reason)
        if not run.stop_pending and equip_six_paths_souls(tick, run, self.settings, self.navigator, GROUP):
            return self._on_page(tick, run, 'PRESET_SOULS', True, expedite=True)
        if self.navigator and other_six_paths_lobby(tick, Scene.LIUDAO):
            run.phase = 'ENTRY'
            navigate_six_paths(tick, self.navigator, Scene.LIUDAO)
            return self.progress(tick, False)
        return self._advance(tick, run)

    def _advance(self, tick, run):
        r = run.round
        if (r.shop_purchase in (ShopPurchase.WAIT_DIALOG, ShopPurchase.WAIT_RESULT)
                and any_hit(tick, GROUP, ('是否购买', '宁息之屿'))):
            return self._on_page(tick, run, 'REST_ISLAND', rest_island(tick, run), expedite=True)
        if overlays(tick, run, self.settings):
            return self._on_page(tick, run, 'OVERLAY', True, expedite=True)
        if settlement(tick, run):
            return self._on_page(tick, run, 'SETTLEMENT', True, expedite=True)
        abandoning_boss = r.boss_abandon_button is not None or r.boss_attempts >= MAX_BOSS_ATTEMPTS
        if abandoning_boss or r.low_recorded:
            # Some trial exits return straight to the lobby without a rating screen.
            if hit(tick, '攻略') and any_hit(tick, GROUP, ('椒图开启', '椒图开启一')):
                if not r.low_recorded:
                    run.give_ups += 1
                finish_rating(run, False, tick)
                return self._on_page(tick, run, 'SETTLEMENT', True, expedite=True)
        if abandoning_boss:
            previous_button = r.boss_abandon_button
            abandon_trial(tick, run)
            # Retrying the same input does not extend the stuck-page watchdog.
            return self._on_page(tick, run, 'BOSS_ABANDON', r.boss_abandon_button != previous_button, expedite=True)
        if hit(tick, '万相之赐'):
            r.island_next = 0
            level = r.level
            acted = reward(tick, run)
            return self._on_page(tick, run, 'REWARD', acted or r.level != level, expedite=True)

        if r.mystic is Mystic.CLOSE and tick.match(LiudaoMysticUI.仿造成功):
            if area(tick, MYSTIC_CLOSE, post_delay=TRANSITION_CLICK_POST_MS):
                r.level += 1
                r.mystic = Mystic.START
                r.island_exit_pending = True
                return self._on_page(tick, run, 'ISLAND_EXIT', True, expedite=True)

        if r.island_exit_pending or r.mystic is Mystic.CLOSE:
            if not (island_selection(tick) or hit(tick, '首领界面')):
                phase = 'ISLAND_EXIT' if r.island_exit_pending else 'MYSTIC_ISLAND'
                return self._on_page(tick, run, phase, False, expedite=True)
            if r.mystic is Mystic.CLOSE:
                r.level += 1  # The copy result closed before the map observation.
                r.mystic = Mystic.START
            r.island_exit_pending = False
            r.island_next = 0

        active_battle = in_battle(tick)
        if boss_timeout(tick, run, self.settings, active_battle=active_battle):
            return self._on_page(tick, run, 'BOSS_WITHDRAWAL', True)
        if active_battle:
            r.island_next = 0
            r.small_battle_reclick_at = 0
            phase = 'BOSS_BATTLE' if r.boss_started is not None else 'BATTLE'
            return self._on_page(tick, run, phase, False)
        if run.phase == 'BATTLE':
            tick.expedite_next_tick(TRANSITION_POLL_MS)

        if not run.stop_pending and midway(tick, run):
            return self._on_page(tick, run, 'MIDWAY', True)
        if r.skip_pending and not run.stop_pending and opening(tick, run):
            return self._on_page(tick, run, 'OPENING', True, expedite=True)

        for phase, markers, step in ISLAND_PAGES:
            if any_hit(tick, GROUP, markers):
                level = r.level
                if phase != 'SELECT_ISLAND':
                    r.island_next = 0  # This is no longer the map whose click is pending.
                    confirm_reward_pick(r)
                acted = step(tick, run)
                if phase == 'SELECT_ISLAND':
                    tick.expedite_next_tick(ISLAND_POLL_MS)
                return self._on_page(tick, run, phase, acted or r.level != level, expedite=acted)

        if self.navigator is None and entry(tick):
            return self._on_page(tick, run, 'ENTRY', True)
        if not run.stop_pending and opening(tick, run):
            return self._on_page(tick, run, 'OPENING', True, expedite=True)
        if navigate_six_paths(tick, self.navigator, Scene.LIUDAO):
            run.phase = 'ENTRY'
        return self.progress(tick, False, expedite=run.phase in {'OPENING', 'OVERLAY', 'REWARD', 'SELECT_ISLAND'})

    def _on_page(self, tick, run, phase, acted, *, expedite=False):
        changed = run.phase != phase
        run.phase = phase
        return self.progress(tick, acted or changed, expedite=expedite)

    def progress(self, tick, acted, *, expedite=False):
        r = self.last_run.round
        current = now(tick)
        if (expedite or current < max(r.island_next, r.small_battle_reclick_at)
                or (r.pick_pending and current - r.pick_pending[1] < PICK_CONFIRM_MS)):
            tick.expedite_next_tick(TRANSITION_POLL_MS)
        if acted:
            self.last_run.since = current
        elif current - self.last_run.since > self.settings.stuck_timeout_ms:
            raise TimeoutError('六道椒图：长时间没有可识别的界面或可执行的动作，停止待人工检查')
        return CONTINUE

    def finish(self, run, reason):
        run.finishing = True
        run.finish_reason = reason
        return CONTINUE
