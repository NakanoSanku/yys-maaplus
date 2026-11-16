"""Explicit state for one exploration execution."""
from dataclasses import dataclass, field
from enum import Enum, auto
from . import battle, chest
from .fodder import FodderReplacement
from ..steps.common import now
from ..steps.settlement import Outcome


class Phase(Enum):
    LOCK = auto()
    FODDER = auto()
    SEARCH = auto()
    BATTLE = auto()
    RESULT = auto()
    CHEST = auto()
    EXIT = auto()
    LIST_CHEST = auto()
    ENTER = auto()
    FINISHED = auto()


class ExitReason(Enum):
    BOSS = auto()
    LIMIT = auto()
    SEARCH_EXHAUSTED = auto()
    FAILURE = auto()
    START_NOT_CONFIRMED = auto()


@dataclass
class ExploreRun:
    phase: Phase = Phase.LOCK
    completed: int = 0
    attacks: int = 0
    victories: int = 0
    swipes: int = 0
    misses: int = 0
    small_boxes: tuple = ()
    unsteady: int = 0
    entries: int = 1
    since: float = 0
    stable_since: float | None = None
    outcome: Outcome = Outcome.NONE
    exit_reason: ExitReason = ExitReason.LIMIT
    chest_state: chest.ChestState = chest.ChestState.FIND
    chest_return: Phase = Phase.SEARCH
    progress: battle.BattleProgress = field(default_factory=battle.BattleProgress)
    fodder: FodderReplacement | None = None
    yielded: bool = False
    reason: str = ''          # why the run stopped short of `times`, in words for the user

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)
        self.stable_since = None


