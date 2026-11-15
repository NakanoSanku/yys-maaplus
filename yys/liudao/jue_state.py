"""孔雀国 has distinct round skills; run statistics/locks are shared with 月之海."""
from dataclasses import dataclass, field
from .state import Round, Run
from ..steps.screen import InputGate


@dataclass
class JueRound(Round):
    level: int = 0  # 力量强化, not 柔风
    thunder: bool = False
    prep_detail: bool = False
    prep_reads: int = 0
    prep_value: tuple | None = None
    pending: tuple | None = None  # key, effect, timestamp; commit only on observed transition
    pending_observations: int = 0
    summon_pending: bool = False
    summon_confirmed: bool = False
    summon_since: float = 0
    reward_checked: bool = False
    boss_entering: bool = False
    boss_confirmed: bool = False
    blessing_ticked: bool = False
    shop_verified: bool = False
    coin_read: int | None = None
    coin_reads: int = 0
    shop_action_pending: str = ''
    skill_check_for: str = ''
    boss_verified: bool = False


@dataclass
class JueRun(Run):
    round: JueRound = field(default_factory=JueRound)
    gate: InputGate = field(default_factory=InputGate)
    started: float | None = None
    phase_at: float = 0
    phase: str = ''

    def reset_round(self):
        self.round = JueRound()
        self.gate.reset()
