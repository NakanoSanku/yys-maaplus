"""Moon trial decisions, settlement counters and per-round state."""

from dataclasses import dataclass, field
from enum import auto, Enum

from ..dungeon_choices import SIX_PATHS_DEFAULT_LOW_RATING_LIMIT
from ..logic import explain
from ..steps import InputGate, Withdrawal, now, resumed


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
    chest_use: bool | None = None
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
    island_exit_pending: str | None = None
    exit_retry_at: float = 0
    exit_deadline: float = 0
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


def record_low(run):
    if run.round.low_recorded:
        return
    run.round.low_recorded = True
    run.low_streak, stop = next_low_streak(run.low_streak, limit=run.low_rating_limit)
    run.stop_pending = run.stop_pending or stop


def confirm_reward_pick(r):
    if r.pick_pending is not None:
        r.level += 1
        r.refreshes = 0
        r.pick_pending = None
