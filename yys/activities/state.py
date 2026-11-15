from dataclasses import dataclass, field
from ..steps.screen import InputGate
from ..steps.raid_battle import Withdrawal


@dataclass
class Run:
    phase: str = 'PAGE'
    since: float | None = None
    completed: int = 0
    attacks: int = 0
    challenge_attempts: int = 0
    active: bool = False
    entered: bool = False
    victory_seen: bool = False
    failed: bool = False
    result_seen: bool = False
    result_absent: int = 0
    locked: bool = False
    marked: bool = False
    marker: object = None
    reminder_ticked: bool = False
    waiting_summon: bool = False
    summon_intent: bool = False
    timed_exit: bool = False
    withdrawal: Withdrawal = Withdrawal.RETURN
    battle_at: float | None = None
    reason: str = ''
    picked: bool = False
    ghost_slot: int | None = None
    gate: InputGate = field(default_factory=InputGate)

    def phase_to(self, name, now):
        if self.phase != name:
            self.phase, self.since = name, now

    def next_battle(self, now):
        self.active = self.entered = self.victory_seen = self.failed = self.result_seen = False
        self.result_absent = self.challenge_attempts = 0
        self.marked = self.timed_exit = False
        self.marker = None
        self.withdrawal = Withdrawal.RETURN
        self.battle_at = None
        self.gate.reset()
        self.phase_to('PAGE', now)
