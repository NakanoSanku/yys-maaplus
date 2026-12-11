"""Shared battle lifecycle and board recognition for breakthrough tasks."""
from dataclasses import dataclass, field
from enum import Enum, auto
from re import fullmatch
from yys.ui.screens.raid.personal_board import PersonalCells
from yys.ui.screens.raid.guild_board import GuildCardUI, GuildCells, GuildStampUI, RAID_COUNT_PATTERN  # noqa: F401 (GuildCells re-export)
from yys.ui.screens.raid.guild_board import RECOVERY_POPUP
from yys.steps import boxes
from yys.steps import StableButton, now, lock_team_step, resumed, round_boundary
from yys.presets import RAID_PRESET_ENTRY, optional_step, panel
from yys.steps import Withdrawal, fight, withdraw
from yys.steps import Outcome, step as settlement_step
from yys.steps import Marking
from maaplus import CONTINUE, DONE
from yys.ui import any_hit, click, locator
from yys.logic import explain
from .common import HandlerResult


class Cell(Enum):
    AVAILABLE = 'available'
    DEFEATED = 'defeated'
    FAILED = 'failed'
    UNKNOWN = 'unknown'
    UNAVAILABLE = 'unavailable'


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


_GUILD_CARD_COLUMNS = (418, 755)
_STAMP_LEFT_OFFSET = 245
_STAMP_START_WIDTH = 71
_STAMP_START_HEIGHT = 75


def _guild_stamp_on_card(stamps, x, top):
    left = x + _STAMP_LEFT_OFFSET
    return any(left <= bx < left + _STAMP_START_WIDTH and top <= by < top + _STAMP_START_HEIGHT
               for bx, by, _, _ in stamps)


def _guild_stamps(tick, marker, cards):
    miss = getattr(getattr(tick, 'runtime', None), 'template_miss_in', None)
    if miss:
        starts = []
        for anchor in _GUILD_CARD_COLUMNS:
            positions = [(top, x) for top, x, _ in cards if abs(x - anchor) <= 3]
            if positions:
                first, last = min(top for top, _ in positions), max(top for top, _ in positions)
                left, right = min(x for _, x in positions), max(x for _, x in positions)
                starts.append((left + _STAMP_LEFT_OFFSET, first, right - left + _STAMP_START_WIDTH,
                               last - first + _STAMP_START_HEIGHT))
        if not starts or miss(marker, tick.image, starts):
            return ()
    # Keep Maa's original search and result ordering for any possible candidate.
    return boxes(tick.match(marker))


def read_guild_board(tick):
    """Read statuses and click areas from the same complete cards on this frame."""
    cards = []
    batch = getattr(getattr(tick, 'runtime', None), 'match_template_groups', None)
    for light, dark in ((GuildCardUI.左列亮卡, GuildCardUI.左列暗卡), (GuildCardUI.右列亮卡, GuildCardUI.右列暗卡)):
        detected = batch(tick.image, ((light,), (dark,)), label='寮突卡片') if batch else NotImplemented
        column = (boxes(tick.match(light)), boxes(tick.match(dark))) if detected is NotImplemented else tuple(
            match.boxes for match in detected)
        for dark_offset, matches in enumerate(column):
            for x, y, _, _ in matches:
                top = y + dark_offset * 2  # both templates relative to the light card's top
                if top + 125 <= 650:
                    cards.append((top, x, bool(dark_offset)))
    if not cards:
        return (), ()
    stamps = _guild_stamps(tick, GuildStampUI.已突破印章, cards)
    light_cards = [card for card in cards if not card[2]]
    failures = None
    cells, areas = [], []
    while cards:
        top = min(row for row, _, _ in cards)
        row = [card for card in cards if card[0] <= top + 3]
        cards = [card for card in cards if card[0] > top + 3]
        for anchor in _GUILD_CARD_COLUMNS:
            column = [card for card in row if abs(card[1] - anchor) <= 3]
            cell = Cell.UNKNOWN
            if len(column) == 1:
                card_top, x, is_dark = column[0]
                if _guild_stamp_on_card(stamps, x, card_top):
                    cell = Cell.DEFEATED
                elif is_dark:
                    cell = Cell.UNAVAILABLE
                else:
                    if failures is None:
                        failures = _guild_stamps(tick, GuildStampUI.失败印章, light_cards)
                    cell = Cell.FAILED if _guild_stamp_on_card(failures, x, card_top) else Cell.AVAILABLE
            cells.append(cell)
            areas.append((anchor + 96, top + 25, 190, 64))
    return tuple(cells), tuple(areas)


def read_cells(tick, guild=False):
    if guild:
        return read_guild_board(tick)[0]
    markers = tuple((getattr(PersonalCells, f'defeated_{index}'), getattr(PersonalCells, f'failed_{index}'))
                    for index in range(9))
    batch = getattr(getattr(tick, 'runtime', None), 'match_template_groups', None)
    if batch:
        detected = batch(tick.image, markers, label='个人突破棋盘')
        if detected is not NotImplemented:
            states = {0: Cell.DEFEATED, 1: Cell.FAILED, None: Cell.AVAILABLE}
            return tuple(states[match.index] for match in detected)
    cells = []
    for defeated, failed in markers:
        if tick.match(defeated):
            cells.append(Cell.DEFEATED)
        elif tick.match(failed):
            cells.append(Cell.FAILED)
        else:
            cells.append(Cell.AVAILABLE)
    return tuple(cells)


def read_raid_count(tick, marker):
    hit = tick.match(marker)
    ratio = fullmatch(RAID_COUNT_PATTERN, hit.text) if hit and hit.text else None
    if ratio:
        remaining, capacity = map(int, ratio.groups())
        if capacity > 0 and remaining <= capacity:
            return remaining, capacity
    return None


class Phase(Enum):
    BOARD = auto()
    PRESET = auto()
    SELECT = auto()
    ENTER_BATTLE = auto()
    BATTLE = auto()
    RETRY_BATTLE = auto()
    RESULT = auto()
    REFRESH = auto()
    REFRESH_RETURN = auto()
    FINISHED = auto()


@dataclass
class RaidRun:
    defeats: int = 0
    phase: Phase = Phase.BOARD
    completed: int = 0
    attacks: int = 0
    failures: list = field(default_factory=lambda: [0] * 9)
    deliberate: int = 0
    ninth_failures: int = 0
    previous_defeated: int = 0
    awaiting_empty_board: bool = False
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
    retry_confirmation_sent: bool = False
    retry_reminder_clicked: bool = False
    retry_can_resend: bool = False
    popup_poll_until: float = 0
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)
    marking: Marking | None = None
    yielded: bool = False
    suspended_seconds_at_preset: float | None = None
    result: HandlerResult | None = None

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)


class RaidHandler:
    preset_entry = RAID_PRESET_ENTRY
    input_post_delay_ms: int | None = None

    def __init__(self, spec, settings):
        self.spec = spec
        self.settings = settings
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    @property
    def current_phase(self):
        run = self.last_run
        if run is None or run.phase is Phase.FINISHED:
            return None
        if run.phase is Phase.RETRY_BATTLE:
            return 'RAID_ENTER_BATTLE'
        if run.phase in (Phase.PRESET, Phase.BATTLE):
            return run.phase.name
        return f'RAID_{run.phase.name}'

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
            tick.state.pop('battle_ended_offline', None)
            return DONE
        if tick.state.get('battle_ended_offline'):
            if run.phase not in (Phase.ENTER_BATTLE, Phase.RETRY_BATTLE, Phase.BATTLE):
                tick.state.pop('battle_ended_offline')
            elif self.spec.on_page(tick):
                tick.state.pop('battle_ended_offline')
                raise RuntimeError(f'{self.spec.name}: 断线期间战斗已结束，返回突破页后未见结算')
        if run.phase is Phase.ENTER_BATTLE:
            return self._enter_battle(tick, run)
        limit = self.settings.battle_timeout_ms if run.phase is Phase.BATTLE else self.settings.wait_timeout_ms
        since = run.since
        if run.phase is Phase.PRESET:
            since = max(since, tick.state.get('preset_application', {}).get('last_confirmed_at', since))
        if now(tick) - since > limit:
            detail = run.reason or 'no repeated attack'
            raise TimeoutError(f'{self.spec.name}: {run.phase.name} timed out; {detail}')
        if run.phase in (Phase.BATTLE, Phase.RESULT) and self._handle_result_screen(tick, run):
            return CONTINUE
        if run.phase is Phase.BOARD and settlement_step(tick, success=self.spec.success, failure=(), intermediate=()) is not Outcome.NONE:
            return CONTINUE
        return self._advance(tick, run)

    def _handle_result_screen(self, tick, run):
        outcome = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
        if outcome in (Outcome.SUCCESS, Outcome.FAILURE) and run.phase is Phase.BATTLE:
            run.outcome = outcome
            run.enter(Phase.RESULT, tick)
        return outcome is not Outcome.NONE

    def _new_run(self, tick):
        return RaidRun(since=now(tick))

    def _advance(self, tick, run):
        if run.phase is Phase.SELECT:
            if (result := self._check_quota(tick, run)) is not None:
                return result
            if self._dismiss_recovery_popup(tick, run):
                return CONTINUE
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

    def _check_quota(self, tick, run):
        return None

    def _dismiss_recovery_popup(self, tick, run):
        if not tick.match(locator(*RECOVERY_POPUP)):
            tick.state.pop('raid_recovery_dismissed', None)
            return False
        run.reason = '次数恢复提示仍遮挡突破棋盘'
        if not tick.state.get('raid_recovery_dismissed'):
            click(tick, *RECOVERY_POPUP)
            tick.state['raid_recovery_dismissed'] = True
        return True

    def _limit_reason(self, run):
        if run.completed >= self.settings.times:
            return 'requested victories reached'
        if self.settings.attack_limit and run.attacks >= self.settings.attack_limit:
            return '已达到进攻上限'
        return ''

    def _board(self, tick, run):
        if not self.spec.on_page(tick) or panel(tick):
            return CONTINUE
        if (result := self._check_quota(tick, run)) is not None:
            return result
        if tick.match(locator(self.spec.group, self.attack_key)):
            return CONTINUE
        if reason := self._limit_reason(run):
            return self._finish(run, reason)
        if self._dismiss_recovery_popup(tick, run):
            return CONTINUE
        cells, areas = self._read_board(tick)
        decision = self._decide(tick, run, cells)
        if decision.action is Action.STOP:
            return self._finish(run, decision.reason)
        if decision.action is Action.WAIT:
            if decision.reason == 'five-minute refresh cooldown':
                return self._finish(run, decision.reason)
            run.reason = decision.reason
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
        elif self.settings.lock_team and lock_team_step(tick, self.spec.group, unlocked, locked):
            return CONTINUE
        run.target = decision.target
        run.intent = decision.action
        run.reason = ''
        run.withdrawal = Withdrawal.RETURN
        if not tick.click_area(areas[run.target], post_delay=self.input_post_delay_ms):
            raise RuntimeError(f'未能选中第 {run.target + 1} 格对手')
        run.enter(Phase.SELECT, tick)
        return CONTINUE

    def _preset(self, tick, run):
        if not panel(tick) and self.spec.on_page(tick):
            if (result := self._check_quota(tick, run)) is not None:
                return result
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
        if self._click_attack(tick, run):
            run.reason = ''
            run.outcome = Outcome.NONE
            run.enter(Phase.ENTER_BATTLE, tick)
        return CONTINUE

    def _click_attack(self, tick, run):
        return click(tick, self.spec.group, self.attack_key, post_delay=self.input_post_delay_ms)

    @staticmethod
    def _battle_entered(tick):
        return (tick.match(locator('battle_prepare', '个人突破_配置队伍'))
                or any_hit(tick, '准备', ('准备', '准备一', '检测在战斗场景')))

    def _enter_battle(self, tick, run):
        if self._battle_entered(tick):
            run.attacks += 1
            run.marking = Marking(self.settings.mark, self.settings.mark_position)
            run.enter(Phase.BATTLE, tick)
            return self._battle(tick, run)
        outcome = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
        if outcome in (Outcome.SUCCESS, Outcome.FAILURE):
            run.attacks += 1
            run.outcome = outcome
            run.enter(Phase.RESULT, tick)
        elif now(tick) - run.since > self.settings.wait_timeout_ms:
            raise TimeoutError(f'{self.spec.name}第 {run.target + 1} 格已点击进攻，尚未确认入战')
        return CONTINUE

    def _battle(self, tick, run):
        if run.intent is Action.LOSE:
            run.withdrawal = withdraw(tick, run.withdrawal, post_delay=self.input_post_delay_ms)
        else:
            fight(tick, run, self.settings.prepare_stable_ms, run.marking)
        return CONTINUE

    def _result(self, tick, run):
        if not self.spec.on_page(tick):
            return CONTINUE
        if run.outcome is Outcome.SUCCESS:
            run.completed += 1
            if run.strategy in (None, Strategy.OFF) and run.target is not None and run.target < len(run.failures):
                run.failures[run.target] = 0
        elif run.outcome is Outcome.FAILURE:
            run.defeats += 1
            if run.intent is Action.LOSE:
                run.deliberate += 1
            elif run.target is not None and run.target < len(run.failures):
                run.failures[run.target] += 1
                explain(tick, f'第 {run.target + 1} 格战败', level='WARNING',
                        target=run.target + 1, failures=run.failures[run.target])
                if run.previous_defeated == 8 and run.strategy is Strategy.KEEP:
                    run.ninth_failures += 1
        run.enter(Phase.BOARD, tick)
        # One attack is settled and the board is showing: safe to hand the screen over.
        return round_boundary(run, self.spec)
