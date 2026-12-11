"""Verified inventory counts and conservative projections for queued soul runs."""
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .persistence import Journal, active_state_root

# An estimate used for scheduling before the next inventory read. Drops depend on
# the stage and active rewards, so these are conservative reserves per victory.
SOUL_DROPS = {'solo': 8, 'sougenbi': 8, 'team': 8, 'qiling': 8}
WARNING = '御魂即将爆仓'
_MAX_AGE = timedelta(days=1)


@dataclass(frozen=True)
class Capacity:
    current: int
    maximum: int


def parse_capacity(text):
    match = re.fullmatch(r'\s*([0-9]{1,5})\s*[/／]\s*([0-9]{1,5})\s*', text or '')
    if match:
        current, maximum = map(int, match.groups())
        if 1000 <= maximum <= 20000 and 0 <= current <= maximum:
            return Capacity(current, maximum)
    return None


def read_capacity(tick):
    from .ui.screens.inventory.soul_inventory import SoulNativeUI

    if tick is not None and tick.match(SoulNativeUI.御魂标题) and tick.match(SoulNativeUI.库容图标):
        reading = tick.match(SoulNativeUI.库容数值)
        if reading and len(set(reading.texts)) <= 1:
            return parse_capacity(reading.text)
    return None


def _has_inventory_chrome(image):
    """Reject unrelated frames by sampling the capacity diamond and the title artwork."""
    if getattr(image, 'shape', ()) != (720, 1280, 3):
        return False
    for x, y, ref in ((438, 27, (89, 195, 227)), (438, 48, (55, 156, 211)),
                      (413, 37, (15, 23, 36)), (126, 35, (86, 140, 175))):
        if any(abs(int(value) - expected) > 30 for value, expected in zip(image[y, x], ref)):
            return False
    return True


class CapacityLedger(Journal):
    def __init__(self, root=None):
        super().__init__('soul_capacity', root)

    def observe(self, value, when=None):
        when = when or datetime.now(timezone.utc)
        self.write({'current': value.current, 'maximum': value.maximum, 'estimated': value.current,
                    'observed_at': when.isoformat()})

    def estimate(self, when=None):
        when = when or datetime.now(timezone.utc)
        data = self.read()
        current, maximum, estimated = (data.get(key) for key in ('current', 'maximum', 'estimated'))
        if any(type(value) is not int for value in (current, maximum, estimated)):
            return None
        if not 0 <= current <= estimated <= maximum or not 1000 <= maximum <= 20000:
            return None
        try:
            stamp = datetime.fromisoformat(data['observed_at'])
            if not timedelta(0) <= when - stamp <= _MAX_AGE:
                return None
        except (KeyError, TypeError, ValueError):
            return None
        return data

    def forecast(self, threshold, battles=0, task='', *, when=None):
        data = self.estimate(when)
        if data is None:
            return None
        projected = data['estimated'] + SOUL_DROPS.get(task, 0) * battles
        if not task and type(data.get('last_projection')) is int:
            projected = max(projected, data['last_projection'])
        data.update(projected=projected, threshold=threshold,
                    warning=WARNING if projected >= data['maximum'] * threshold else '')
        return data

    def record_warning(self, projected, when=None):
        if (data := self.estimate(when)) is not None and data.get('last_projection') != projected:
            data['last_projection'] = projected
            self.write(data)

    def record_wins(self, task, wins, when=None):
        if wins > 0 and task in SOUL_DROPS and (data := self.estimate(when)) is not None:
            data['estimated'] = min(data['maximum'], data['estimated'] + SOUL_DROPS[task] * wins)
            self.write(data)


class CapacityObserver:
    """Sample only within the anchored inventory view and after two agreeing frames."""
    def __init__(self):
        self.root = None
        self.last = None
        self.recorded = None
        self.header = None

    def __call__(self, tick):
        root = active_state_root()
        if root != self.root:
            self.root, self.last, self.recorded, self.header = root, None, None, None
        image = getattr(tick, 'image', None)
        if not _has_inventory_chrome(image):
            self.last = self.recorded = self.header = None
            return
        header = image[22:59, 462:625].tobytes()
        if header == self.header and self.recorded is not None:
            self.last = self.recorded
            return
        try:
            value = read_capacity(tick)
        except RuntimeError:
            self.last = self.recorded = self.header = None
            logging.getLogger(__name__).debug('未能识别御魂库容', exc_info=True)
            return
        if value is None:
            self.last = self.recorded = None
        elif value == self.last == self.recorded:
            self.header = header
        elif value == self.last and value != self.recorded:
            try:
                CapacityLedger().observe(value)
            except (OSError, ValueError):
                logging.getLogger(__name__).debug('未能记录御魂库容', exc_info=True)
            else:
                self.recorded = value
                self.header = header
        self.last = value
