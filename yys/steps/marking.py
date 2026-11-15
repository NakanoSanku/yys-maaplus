"""Optional, once per battle; never scan bars when disabled. UNVERIFIED markers."""
from copy import deepcopy
from maaplus import UI
from ..ui import locator
from ..decisions.marking import mark_region
from .observed import boxes
from ..exploration.search import steady_box
from .common import now

_bar = deepcopy(locator('个人突破', '血条'))
_bar.roi = (0, 0, 1280, 490)
BloodUI = type('BloodUI', (UI,), {'bars': _bar})


class Marking:
    def __init__(self, enabled, position):
        self.enabled = enabled
        self.position = position
        self.attempts = 0
        self.next_at = 0
        self.previous = ()
        self.done = False

    def step(self, tick):
        if not self.enabled or self.done or self.attempts >= 3 or now(tick) < self.next_at:
            return False
        region = mark_region(boxes(tick.match(BloodUI.bars)), self.position)
        current = (region,) if region else ()
        target = steady_box(self.previous, current)
        self.previous = current
        self.attempts += 1
        self.next_at = now(tick) + 1200
        if target:
            tick.click_area(target)
            self.done = True
            return True
        return False
