"""Normal (non-YOLO) search policy from 探索核心.js."""
from enum import Enum


class SearchAction(Enum):
    WAIT = 'wait'
    BOSS = 'boss'
    SMALL = 'small'
    CHEST = 'chest'
    SWIPE = 'swipe'
    EXIT = 'exit'


def choose(visible, swipes, *, stable=True):
    if swipes < 0:
        raise ValueError('swipes cannot be negative')
    if not stable:
        return SearchAction.WAIT
    if 'chest' in visible:
        return SearchAction.CHEST
    if 'boss' in visible:
        return SearchAction.BOSS
    if 'small' in visible:
        return SearchAction.SMALL
    return SearchAction.EXIT if swipes >= 4 else SearchAction.SWIPE


def swipe(tick):
    # Legacy normal-map swipe is deliberately high, away from monsters.
    return tick.swipe([(1120, 160), (400, 160)], duration=470)


# Live 2026-11-13: after a battle the remaining small monsters run off at
# several hundred px/s, so the ADB screenshot-to-click delay misses a moving
# icon. Click only an icon that stayed put between two observations.
STEADY_TOLERANCE_PX = 8
MAX_UNSTEADY_CHECKS = 6


def steady_box(previous, current, tolerance=STEADY_TOLERANCE_PX):
    """First current box whose position matches a box from the previous observation."""
    for box in current:
        for old in previous:
            if abs(box[0] - old[0]) <= tolerance and abs(box[1] - old[1]) <= tolerance:
                return box
    return None
