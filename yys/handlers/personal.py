"""个人突破的选敌、保级和刷新策略。"""
import time

from maaplus import CONTINUE

from ..logic import explain
from ..persistence import RefreshCooldown
from ..steps import InputGate, now, panel
from ..ui import any_hit, click, locator
from ..ui.screens.raid.personal_board import PERSONAL_AREAS
from .raid import Action, Cell, Decision, Phase, RaidHandler, RaidRun, Strategy

# Auto.js 个突新.js levelPriority: (level, strategy) in priority order. A level
# counts only when at least four board badges match it. 57/58 keep the current
# breakthrough level, 55/56 attack normally (旧"升级策略"), 59/60 drop a level.
LEVEL_PRIORITY = (
    (57, Strategy.KEEP),
    (58, Strategy.KEEP),
    (56, Strategy.OFF),
    (55, Strategy.OFF),
    (59, Strategy.DROP),
    (60, Strategy.DROP),
)
LEVEL_MIN_COUNT = 4


def level_strategy(counts):
    """Map badge counts per opponent level to the legacy automatic strategy."""
    for level, strategy in LEVEL_PRIORITY:
        if counts.get(level, 0) >= LEVEL_MIN_COUNT:
            return strategy
    return Strategy.OFF


def personal(cells, failures, *, strategy=Strategy.OFF, deliberate=0,
             ninth_failures=0, cooldown_until=0, now=0, tickets=True):
    if len(cells) != 9 or len(failures) != 9:
        raise ValueError('Personal board must have nine cells and counters')
    if not isinstance(strategy, Strategy) or any(not isinstance(cell, Cell) for cell in cells):
        raise ValueError('Explicit cell and strategy enums required')
    if any(type(n) is not int or n < 0 for n in (*failures, deliberate, ninth_failures)):
        raise ValueError('Failure counters must be nonnegative integers')
    if not tickets:
        return Decision(Action.STOP, reason='no tickets')
    if Cell.UNKNOWN in cells:
        return Decision(Action.WAIT, reason='incomplete board')
    defeated = cells.count(Cell.DEFEATED)
    if defeated == 9:
        return Decision(Action.WAIT, reason='automatic nine-win refresh')
    remaining = [i for i, cell in enumerate(cells) if cell is not Cell.DEFEATED]
    keeping_ninth = strategy is Strategy.KEEP and defeated == 8
    refresh = (strategy is Strategy.DROP and deliberate >= 9) or (keeping_ninth and ninth_failures >= 6)
    if not refresh:
        if strategy is Strategy.DROP or (keeping_ninth and deliberate < 4):
            return Decision(Action.LOSE, remaining[0])
        if keeping_ninth:
            return Decision(Action.ATTACK, remaining[0])
        available = [i for i in remaining if failures[i] < 3]
        if available:
            return Decision(Action.ATTACK, available[0])
    if now < cooldown_until:
        return Decision(Action.WAIT, reason='five-minute refresh cooldown')
    return Decision(Action.REFRESH, reason='all targets exhausted or strategy complete')


STRATEGY_TEXT = {
    Strategy.OFF: '正常进攻：按格子顺序打，同一个对手失败 3 次就跳过',
    Strategy.KEEP: '保级：前 8 个正常打；打第 9 个之前先故意输 4 次，避免升级',
    Strategy.DROP: '降级：故意输（进入后立即退出）满 9 次后刷新对手',
}


class PersonalHandler(RaidHandler):
    board_areas = PERSONAL_AREAS
    attack_key = '个突_进攻'

    def __init__(self, spec, settings, cooldown=None):
        super().__init__(spec, settings)
        self.cooldown = cooldown or RefreshCooldown()

    def _new_run(self, tick):
        deadline = self.cooldown.read()
        return RaidRun(since=now(tick), cooldown_until=deadline)

    def _read_board(self, tick):
        if tick.match(locator('personal_no_ticket_dialog', '突破无票')):
            return (), self.board_areas
        return super()._read_board(tick)

    def _board(self, tick, run):
        result = super()._board(tick, run)
        if run.phase is Phase.SELECT:
            tick.state['personal_selection_retry'] = InputGate(next_at=now(tick) + 3000)
        return result

    def _select(self, tick, run):
        gate = tick.state.get('personal_selection_retry')
        if panel(tick) or any_hit(tick, '结算', ('settlements/个突达摩结算', 'settlements/个突加成结算')):
            if gate is not None:
                gate.previous = None
            return CONTINUE
        result = super()._select(tick, run)
        if run.phase is not Phase.SELECT:
            return result  # The opponent popup accepted the one attack for this selection.
        if gate is None or now(tick) < gate.next_at:
            return CONTINUE
        if not self.spec.on_page(tick) or not tick.match(locator('personal_board', '刷新')):
            gate.previous = None
            return CONTINUE
        cells, _ = self._read_board(tick)
        decision = self._decide(tick, run, cells)
        lock = self.spec.unlocked if run.intent is Action.LOSE else self.spec.locked
        if ((decision.action, decision.target) != (run.intent, run.target)
                or not any_hit(tick, self.spec.group, lock)):
            run.target = None
            run.enter(Phase.BOARD, tick)
            return CONTINUE
        if gate.serial >= 2:
            run.reason = f'第 {run.target + 1} 格重选两次，仍未打开对手详情，未发起进攻'
            return CONTINUE
        area = self.board_areas[run.target]
        if gate.target(tick, (run.target, cells), area):
            explain(tick, f'选中第 {run.target + 1} 格后仍是棋盘，重新选择对手', retry=gate.serial)
        return CONTINUE

    def _decide(self, tick, run, cells):
        if tick.match(locator('personal_no_ticket_dialog', '突破无票')):
            return Decision(Action.STOP, reason='no tickets')
        defeated = cells.count(Cell.DEFEATED)
        if run.previous_defeated >= 8 and defeated == 0:
            self._reset_board(run)
        run.previous_defeated = defeated
        for index, cell in enumerate(cells):
            if cell is Cell.FAILED:
                run.failures[index] = max(1, run.failures[index])
        if run.strategy is None:
            run.strategy = self._board_strategy(tick)
            if self.settings.strategy != 'auto':
                explain(tick, f'策略（配置 strategy = {self.settings.strategy}）：{STRATEGY_TEXT[run.strategy]}')
        return personal(cells, run.failures, strategy=run.strategy,
                        deliberate=run.deliberate, ninth_failures=run.ninth_failures,
                        cooldown_until=run.cooldown_until, now=time.time())

    def _handle_board_action(self, tick, run):
        if click(tick, 'personal_board', '刷新'):
            run.enter(Phase.REFRESH, tick)
        return CONTINUE

    def _advance(self, tick, run):
        if run.phase is Phase.REFRESH:
            return self._refresh(tick, run)
        if run.phase is Phase.REFRESH_RETURN:
            return self._refresh_return(tick, run)
        return super()._advance(tick, run)

    def _board_strategy(self, tick):
        if self.settings.strategy != 'auto':
            return Strategy(self.settings.strategy)
        counts = {}

        def has_level(strategy):
            for level, preference in LEVEL_PRIORITY:
                if preference is strategy:
                    counts[level] = len(tick.match(locator('个人突破', f'jb{level}')).boxes)
                    if counts[level] >= LEVEL_MIN_COUNT:
                        return True
            return False

        # Normal-level badges affect the decision only when they take precedence over a drop.
        if not has_level(Strategy.KEEP) and has_level(Strategy.DROP):
            has_level(Strategy.OFF)
        counts = {level: counts[level] for level, _ in LEVEL_PRIORITY if level in counts}
        strategy = level_strategy(counts)
        seen = '、'.join(f'{level}级 {n} 个' for level, n in counts.items() if n) or '未识别到保级或降级等级'
        board = tick.state.get('personal_strategy_board', 0) + 1
        tick.state['personal_strategy_board'] = board
        explain(tick, f'第 {board} 盘对手等级 {seen}，策略 {strategy.value}',
                board=board, levels=counts, strategy=strategy.value)
        return strategy

    def _refresh(self, tick, run):
        # Write ahead of confirmation: a crash may impose extra waiting, never
        # permit a second refresh inside five minutes.
        if tick.match(locator('personal_refresh_dialog', '刷新确认')):
            run.cooldown_until = self.cooldown.start(time.time())
            click(tick, 'personal_refresh_dialog', '刷新确认')
            run.enter(Phase.REFRESH_RETURN, tick)
        return CONTINUE

    def _refresh_return(self, tick, run):
        if self.spec.on_page(tick) and not tick.match(locator('personal_refresh_dialog', '刷新确认')):
            self._reset_board(run)
            run.enter(Phase.BOARD, tick)
        return CONTINUE

    def _reset_board(self, run):
        # Opponent levels can change after either kind of refresh. A configured strategy lasts the whole run.
        if self.settings.strategy == 'auto':
            run.strategy = None
        run.failures = [0] * 9
        run.deliberate = 0
        run.ninth_failures = 0
        run.previous_defeated = 0
