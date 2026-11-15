from dataclasses import dataclass, field
from ..steps.screen import InputGate
from ..steps.raid_battle import Withdrawal


@dataclass
class Run:
    phase: str = 'WAIT_ATTACK'
    since: float | None = None
    completed: int = 0
    attacks: int = 0
    counts: dict = field(default_factory=lambda: {'精英': 0, '副将': 0, '首领': 0})
    snake_completed: int = 0
    targets: list = field(default_factory=list)
    index: int = 0
    snake_prepared: bool = False
    current_domain: str | None = None
    selected_domain: str | None = None
    sealed: set = field(default_factory=set)
    unavailable: set = field(default_factory=set)
    defeated_reads: int = 0
    scan_reads: int = 0
    battle_started: float | None = None
    challenge_at: float | None = None
    victory_seen: bool = False
    failed: bool = False
    withdrawing: bool = False
    withdrawal: Withdrawal = Withdrawal.RETURN
    exit_at: float | None = None
    reason: str = ''
    close_pending: bool = False
    gate: InputGate = field(default_factory=InputGate)

    @property
    def target(self):
        return self.targets[self.index] if self.index < len(self.targets) else None

    def enter(self, phase, now):
        self.phase, self.since = phase, now

    def advance(self, now):
        self.index += 1
        self.gate.reset()
        self.defeated_reads = self.scan_reads = 0
        self.battle_started = self.challenge_at = self.exit_at = None
        self.victory_seen = self.withdrawing = False
        self.withdrawal = Withdrawal.RETURN
        self.enter('OPEN_REPORT', now)
