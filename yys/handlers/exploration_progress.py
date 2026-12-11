"""探索战斗观察、章节进度与结算状态。"""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, auto

from ..steps import Outcome, StableButton, now
from ..ui import any_hit, locator
from .exploration_chapter import ChapterPhase
from .exploration_fodder import FodderReplacement


class Monster(Enum):
    SMALL = 'small'
    BOSS = 'boss'


@dataclass
class BattleProgress:
    monster: Monster = Monster.SMALL
    left_map: bool = False
    off_map_frames: int = 0
    prepare_observed: bool = False
    combat_observed: bool = False
    victory_animation_observed: bool = False
    formation_since: float | None = None
    formation_last_seen: float | None = None
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)

    @property
    def confirmed(self):
        return self.prepare_observed or self.combat_observed or self.victory_animation_observed

    def observe(self, tick, wait_ms):
        if self.combat_observed:
            return
        self.combat_observed = bool(
            tick.match(locator('battle', '准备_检测在战斗场景'))
            or tick.match(locator('battle', '自动战斗_战斗界面鬼火8'))
        )
        if not self.prepare_observed:
            self.prepare_observed = any_hit(tick, '准备', ('准备', '准备一'))
        if self.combat_observed or self.prepare_observed or not tick.match(locator('battle_prepare', '探索站位蓝圈')):
            self.formation_since = self.formation_last_seen = None
            return
        current = now(tick)
        if self.formation_last_seen is None or current - self.formation_last_seen > wait_ms / 2:
            self.formation_since = current
        self.formation_last_seen = current

    def timeout_reason(self, tick, wait_ms):
        if self.victory_animation_observed:
            evidence = '已看到胜利动画，等待最终结算超时'
        elif self.combat_observed:
            evidence = '已看到战斗鬼火，等待结算超时'
        elif self.prepare_observed:
            evidence = '已看到准备按钮，等待战斗鬼火或结算超时'
        elif self.formation_since is not None and now(tick) - self.formation_since >= wait_ms:
            evidence = '已离开章节地图，持续停在站位蓝圈，未看到准备、战斗鬼火或结算。可重新进入游戏后继续剩余章节'
        elif self.left_map:
            evidence = '已离开章节地图，等待准备、战斗鬼火或结算超时'
        else:
            evidence = '点怪后章节地图仍可见，等待开战超时'
        return f'探索进攻结果未知。{evidence}'


def counts(monster, victory):
    if not victory:
        return (0, 0)
    return (1, 1 if monster is Monster.BOSS else 0)


class ChestState(Enum):
    FIND = auto()
    REWARD = auto()
    RETURN = auto()
    DONE = auto()


def chest_action(state, visible):
    if state is ChestState.FIND:
        return ChestState.REWARD if 'chest' in visible else ChestState.DONE
    if state is ChestState.REWARD and 'reward' in visible:
        return ChestState.RETURN
    if state is ChestState.RETURN and 'page' in visible:
        return ChestState.DONE
    return state


class Phase(Enum):
    BUFF_ON = auto()
    BUFF_OFF = auto()
    PRESET = auto()
    LOCK = auto()
    FODDER = auto()
    SEARCH = auto()
    STARTING = auto()
    BATTLE = auto()
    RESULT = auto()
    CHEST = auto()
    EXIT = auto()
    LIST_CHEST = auto()
    ENTER = auto()
    FINISHED = auto()


ACTIVE_BATTLE_PHASES = (Phase.STARTING, Phase.BATTLE)


class ExitReason(Enum):
    STAMINA_BUDGET = auto()
    BOSS = auto()
    TICKETS_FULL = auto()
    SEARCH_EXHAUSTED = auto()
    EXP_EXHAUSTED = auto()
    FAILURE = auto()
    START_NOT_CONFIRMED = auto()


@dataclass
class ExploreRun:
    phase: Phase = Phase.LOCK
    completed: int = 0
    attacks: int = 0
    victories: int = 0
    defeats: int = 0
    swipes: int = 0
    misses: int = 0
    entries: int = 1
    chapter_phase: ChapterPhase = ChapterPhase.LOCATE
    chapter_observation: dict[str, str | int] | None = None
    confirmed_challenge: dict[str, str | int] | None = None
    since: float = 0
    stable_since: float | None = None
    outcome: Outcome = Outcome.NONE
    exit_reason: ExitReason | None = None
    chest_state: ChestState = ChestState.FIND
    chest_return: Phase = Phase.SEARCH
    list_chest_boxes: tuple = ()
    list_chest_scan_at: float = 0
    progress: BattleProgress = field(default_factory=BattleProgress)
    fodder: FodderReplacement | None = None
    buff_script: Callable | None = None
    buffs_active: bool = False
    disabling_rotation: bool = False
    yielded: bool = False
    # Scheduler suspension time at the last verified deployment. A cut-in can change the party.
    suspended_seconds_at_preset: float | None = None
    reason: str = ''          # why the run stopped short of `times`, in words for the user

    def enter(self, phase, tick, *, reset_clock=True):
        self.phase = phase
        if reset_clock:
            self.since = now(tick)
        self.stable_since = None
        if phase is Phase.LOCK:
            self.disabling_rotation = False
        if phase is Phase.LIST_CHEST:
            self.list_chest_boxes = ()
