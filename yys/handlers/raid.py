"""Shared battle lifecycle and board recognition for breakthrough tasks."""
from dataclasses import dataclass, field
from enum import Enum, auto
from yys.ui.screens.raid.personal_board import PersonalCells
from yys.ui.screens.raid.guild_board import GuildCardUI, GuildCells, GuildStampUI
from yys.steps import boxes
from yys.steps import RAID_PRESET_ENTRY, StableButton, now, lock_team_step, optional_step, panel, resumed, round_boundary
from yys.steps import Withdrawal, fight, withdraw
from yys.steps import Outcome, step as settlement_step
from yys.steps import Marking
from maaplus import CONTINUE, DONE
from yys.ui import click, locator
from yys.logic import explain


class Cell(Enum):
    AVAILABLE = 'available'
    DEFEATED = 'defeated'
    FAILED = 'failed'
    UNKNOWN = 'unknown'


class Strategy(Enum):
    OFF = 'off'
    KEEP = 'keep'
    DROP = 'drop'


class Action(Enum):
    ATTACK = 'attack'
    LOSE = 'deliberate_loss'
    REFRESH = 'refresh'
    WAIT = 'wait'
    STOP = 'stop'
    SCROLL = 'scroll'


@dataclass(frozen=True)
class Decision:
    action: Action
    target: int | None = None
    reason: str = ''


def _guild_stamp_on_card(stamps, x, top):
    return any(x + 245 <= bx <= x + 315 and top <= by < top + 75 for bx, by, _, _ in stamps)


def read_guild_board(tick):
    """Read statuses and click areas from the same complete cards on this frame."""
    cards = []
    for light, dark in ((GuildCardUI.左列亮卡, GuildCardUI.左列暗卡), (GuildCardUI.右列亮卡, GuildCardUI.右列暗卡)):
        for marker, is_dark in ((light, False), (dark, True)):
            for x, y, _, _ in boxes(tick.match(marker)):
                top = y + (2 if is_dark else 0)  # both templates relative to the light card's top
                if top + 125 <= 650:
                    cards.append((top, x, is_dark))
    if not cards:
        return (), ()
    stamps = boxes(tick.match(GuildStampUI.已突破印章))
    failures = None
    cells, areas = [], []
    while cards:
        top = min(row for row, _, _ in cards)
        row = [card for card in cards if card[0] <= top + 3]
        cards = [card for card in cards if card[0] > top + 3]
        for anchor in (418, 755):
            column = [card for card in row if abs(card[1] - anchor) <= 3]
            cell = Cell.UNKNOWN
            if len(column) == 1:
                card_top, x, is_dark = column[0]
                if _guild_stamp_on_card(stamps, x, card_top):
                    cell = Cell.DEFEATED
                elif not is_dark:
                    if failures is None:
                        failures = boxes(tick.match(GuildStampUI.失败印章))
                    cell = Cell.FAILED if _guild_stamp_on_card(failures, x, card_top) else Cell.AVAILABLE
            cells.append(cell)
            areas.append((anchor + 96, top + 25, 190, 64))
    return tuple(cells), tuple(areas)


def read_cells(tick, guild=False):
    if guild:
        return read_guild_board(tick)[0]
    cells = []
    for index in range(9):
        if tick.match(getattr(PersonalCells, f'defeated_{index}')):
            cells.append(Cell.DEFEATED)
        elif tick.match(getattr(PersonalCells, f'failed_{index}')):
            cells.append(Cell.FAILED)
        else:
            cells.append(Cell.AVAILABLE)
    return tuple(cells)


class Phase(Enum):
    BOARD = auto()
    PRESET = auto()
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
    suspended_seconds_at_preset: float | None = None

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)


class RaidHandler:
    preset_entry = RAID_PRESET_ENTRY

    def __init__(self, spec, settings):
        self.spec = spec
        self.settings = settings
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        return self._tick(tick)

    def _tick(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = self._new_run(tick)
        run = tick.state['battle']
        self.last_run = run
        network_resumed = 'network_resumed_from' in tick.state
        resumed(run, tick)
        if tick.state.pop('recovered_to_home', False):
            if run.phase not in (Phase.BOARD, Phase.PRESET, Phase.SELECT):
                raise RuntimeError('Raid interrupted by recovery; target result is unknown')
            run.target = None
            run.suspended_seconds_at_preset = None
            run.enter(Phase.BOARD, tick)
        elif network_resumed:
            run.suspended_seconds_at_preset = None
            if run.phase is Phase.SELECT:
                raise RuntimeError('突破重连后无法确认已选对手，未发起进攻')
            if run.phase is Phase.PRESET and not panel(tick):
                run.enter(Phase.BOARD, tick)
        if run.phase is Phase.FINISHED:
            return DONE
        limit = self.settings.battle_timeout_ms if run.phase is Phase.BATTLE else self.settings.wait_timeout_ms
        if now(tick) - run.since > limit:
            detail = run.reason or 'no repeated attack'
            raise TimeoutError(f'{self.spec.name}: {run.phase.name} timed out; {detail}')
        if run.phase in (Phase.BATTLE, Phase.RESULT):
            outcome = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
            if outcome in (Outcome.SUCCESS, Outcome.FAILURE) and run.phase is Phase.BATTLE:
                run.outcome = outcome
                run.enter(Phase.RESULT, tick)
            if outcome is not Outcome.NONE:
                return CONTINUE
        return self._advance(tick, run)

    def _new_run(self, tick):
        return RaidRun(since=now(tick))

    def _advance(self, tick, run):
        return {
            Phase.BOARD: self._board,
            Phase.PRESET: self._preset,
            Phase.SELECT: self._select,
            Phase.BATTLE: self._battle,
            Phase.RESULT: self._result,
        }[run.phase](tick, run)

    def _finish(self, run, reason):
        run.reason = reason
        run.phase = Phase.FINISHED
        return DONE

    def _needs_preset(self, tick, run, action):
        return (action is Action.ATTACK and self.settings.preset_enabled
                and run.suspended_seconds_at_preset != tick.context.excluded_seconds)

    def _read_board(self, tick):
        return read_cells(tick), self.board_areas

    def _board(self, tick, run):
        if not self.spec.on_page(tick):
            return CONTINUE
        if tick.match(locator(self.spec.group, self.attack_key)) or panel(tick):
            return CONTINUE
        if run.completed >= self.settings.times:
            return self._finish(run, 'requested victories reached')
        cells, areas = self._read_board(tick)
        decision = self._decide(tick, run, cells)
        if decision.action is Action.STOP:
            return self._finish(run, decision.reason)
        if decision.action is Action.WAIT:
            if decision.reason == 'five-minute refresh cooldown':
                return self._finish(run, decision.reason)
            return CONTINUE
        if decision.action in (Action.REFRESH, Action.SCROLL):
            return self._handle_board_action(tick, run)
        if self._needs_preset(tick, run, decision.action):
            if not tick.match(locator(*self.preset_entry)):
                run.reason = '棋盘未识别到队伍预设入口，未选择对手'
                return CONTINUE
            run.reason = ''
            run.target = None
            tick.state.pop('preset_application', None)
            run.enter(Phase.PRESET, tick)
            return self._preset(tick, run)
        unlocked, locked = self.spec.unlocked, self.spec.locked
        if decision.action is Action.LOSE:
            unlocked, locked = locked, unlocked
        if lock_team_step(tick, self.spec.group, unlocked, locked):
            return CONTINUE
        run.target = decision.target
        run.intent = decision.action
        run.reason = ''
        run.withdrawal = Withdrawal.RETURN
        if not tick.click_area(areas[run.target]):
            raise RuntimeError(f'未能选中第 {run.target + 1} 格对手')
        run.enter(Phase.SELECT, tick)
        return CONTINUE

    def _preset(self, tick, run):
        if optional_step(tick, self.settings, entry=self.preset_entry):
            run.suspended_seconds_at_preset = tick.context.excluded_seconds
            # Read the board again after the modal closes. The available target or quota may have changed.
            run.enter(Phase.BOARD, tick)
        return CONTINUE

    def _select(self, tick, run):
        # The selected opponent popup dims/occludes the board marker. SELECT
        # was entered only from a recognized board with an explicit target.
        if run.target is None or self._needs_preset(tick, run, run.intent):
            raise RuntimeError('突破对手或队伍预设尚未确认，未发起进攻')
        if click(tick, self.spec.group, self.attack_key):
            run.marking = Marking(self.settings.mark, self.settings.mark_position)
            run.attacks += 1
            run.outcome = Outcome.NONE
            run.enter(Phase.BATTLE, tick)
        return CONTINUE

    def _battle(self, tick, run):
        if run.intent is Action.LOSE:
            run.withdrawal = withdraw(tick, run.withdrawal)
        else:
            fight(tick, run, self.settings.prepare_stable_ms, run.marking)
        return CONTINUE

    def _result(self, tick, run):
        if not self.spec.on_page(tick):
            return CONTINUE
        if run.outcome is Outcome.SUCCESS:
            run.completed += 1
            if run.strategy in (None, Strategy.OFF):
                run.failures[run.target] = 0
        elif run.intent is Action.LOSE:
            run.deliberate += 1
        else:
            run.failures[run.target] += 1
            explain(tick, f'第 {run.target + 1} 格战败', level='WARNING',
                    target=run.target + 1, failures=run.failures[run.target])
            if run.previous_defeated == 8 and run.strategy is Strategy.KEEP:
                run.ninth_failures += 1
        run.enter(Phase.BOARD, tick)
        # One attack is settled and the board is showing: safe to hand the screen over.
        return round_boundary(run, self.spec)
