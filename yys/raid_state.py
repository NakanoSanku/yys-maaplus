"""Explicit state for one breakthrough execution."""
from dataclasses import dataclass, field
from enum import Enum, auto
from .decisions.raid import Action, Strategy
from .steps.common import StableButton, now
from .steps.raid_battle import Withdrawal
from .steps.settlement import Outcome
from .steps.marking import Marking


class Phase(Enum):
    BOARD = auto()
    SELECT = auto()
    BATTLE = auto()
    RESULT = auto()
    REFRESH = auto()
    REFRESH_RETURN = auto()
    FINISHED = auto()


@dataclass
class RaidRun:
    phase: Phase = Phase.BOARD
    completed: int = 0
    attacks: int = 0
    failures: list = field(default_factory=lambda: [0] * 9)
    deliberate: int = 0
    ninth_failures: int = 0
    previous_defeated: int = 0
    target: int | None = None
    # Effective personal strategy for the current board; None = not decided yet.
    strategy: Strategy | None = None
    intent: Action = Action.ATTACK
    outcome: Outcome = Outcome.NONE
    since: float = 0
    cooldown_until: float = 0
    reason: str = ''
    scrolls: int = 0
    withdrawal: Withdrawal = Withdrawal.RETURN
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)
    marking: Marking | None = None
    yielded: bool = False

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)


