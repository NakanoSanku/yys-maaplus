"""Explicit state for 六道之门·月之海: per-round route state and per-run counters."""
from dataclasses import dataclass, field
from enum import Enum, auto
from ..decisions.liudao import RouteState
from ..steps.raid_battle import Withdrawal


class Mystic(Enum):
    """神秘之屿 仿造 sequence (Auto.js 神秘之屿): pick 柔风, confirm copy, then confirm."""
    START = auto()
    COPY = auto()
    CONFIRM = auto()
    CLOSE = auto()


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
    boss_started: float | None = None
    abandoned: bool = False       # 放弃试炼/放弃前行: double chest is cancelled
    low_recorded: bool = False
    settled: bool = False         # 结算获得奖励 dismissed; waiting for 六道通关结算
    rating_ji: bool = False
    normal_chosen: bool = False   # 普通 picked on the current battle island
    skip_pending: bool = False    # 开局跳过 clicked; next tick clicks the skip region
    reminder_pending: bool = False
    pick_pending: tuple | None = None   # (slot, clicked_at) until the reward page changes
    resume_next: float = 0
    island_next: float = 0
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
    stop_pending: bool = False    # three low ratings: leave the dungeon, then stop
    finishing: bool = False
    finish_reason: str = ''
    locks: dict = field(default_factory=lambda: {'small': False, 'elite': False, 'boss': False})
    round: Round = field(default_factory=Round)

    def reset_round(self):
        self.round = Round()
