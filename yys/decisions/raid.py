"""Auto.js 个突新.js / 寮突.js target policies, independent of recognition."""
from dataclasses import dataclass
from enum import Enum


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


@dataclass(frozen=True)
class Decision:
    action: Action
    target: int | None = None
    reason: str = ''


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


def guild(cells, *, attempts=True, selected=True):
    if len(cells) != 8:
        raise ValueError('Guild viewport must have eight cells')
    if any(not isinstance(cell, Cell) for cell in cells):
        raise ValueError('Explicit cell enums required')
    if not selected:
        return Decision(Action.STOP, reason='no guild selected')
    if not attempts:
        return Decision(Action.STOP, reason='no guild attempts')
    if Cell.UNKNOWN in cells:
        return Decision(Action.WAIT, reason='incomplete guild viewport')
    # Legacy scans in row order: a defeated target stops this pass; failed rows
    # are skipped immediately, unlike personal retries. No personal refresh.
    for index, cell in enumerate(cells):
        if cell is Cell.FAILED:
            continue
        if cell is Cell.DEFEATED:
            return Decision(Action.STOP, reason='guild target already defeated')
        return Decision(Action.ATTACK, index)
    return Decision(Action.SCROLL)
