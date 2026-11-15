"""六道之门·月之海（Auto.js 六道椒图.js）的纯决策：柔风抱暖路线、岛屿优先级、首领与评分。

旧版用「柔风选择次数」表示柔风抱暖的等级（开局即 1 级）；4 级以上才挑战首领。
"""
from dataclasses import dataclass
from enum import Enum

MAX_REFRESHES = 3          # 每次奖励界面最多刷新 3 次
REFRESH_COST = 50          # 每次刷新 50 金币
SHOP_PRICE = 300           # 宁息之屿购买柔风 300 金币
BOSS_LEVEL = 4             # 柔风 4 级才打首领，否则放弃试炼
MAX_BOSS_ATTEMPTS = 2      # 首领战斗超时最多重打 2 次
LOW_RATING_STOP = 3        # 连续 3 次低评分后退出副本并停止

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


def settle(rating_ji, low_streak, already_low=False):
    """Auto.js 结算: only a 极 rating counts; three low ratings in a row stop the task.

    already_low: this round was already recorded as low (give up / abandoned battle).
    """
    if rating_ji:
        return Rating(True, 0, False)
    streak = low_streak if already_low else low_streak + 1
    return Rating(False, streak, streak >= LOW_RATING_STOP)


def record_low(low_streak):
    """A give-up or abandoned battle records one low rating for the round."""
    streak = low_streak + 1
    return streak, streak >= LOW_RATING_STOP
