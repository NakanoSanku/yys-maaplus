"""探索阵容自动轮换与候补式神补充。"""

from enum import Enum, auto
import re

from maaplus import CONTINUE, DONE

from ..dungeon_choices import EXPLORATION_FODDER_LIMIT
from ..steps import boxes, now
from ..ui import click, locator


# The game's editor keeps fixed and reserve teams in separate selectable panes.
FODDER_EDITOR = 'explore_fodder'
ROTATION = 'explore_rotation'
FODDER_FILTERS = {'n': ('N卡', 'N已选'), 'material': ('素材', '素材已选')}
FODDER_SCROLLS = 10
FODDER_BATCH_SIZE = 10  # Game help limits a held card to ten of the same shikigami.

class Stage(Enum):
    OPEN = auto()
    READ = auto()
    FOCUS = auto()
    FILTER = auto()
    FILL = auto()
    ADD = auto()
    REOPEN = auto()
    VERIFY_SAVE = auto()
    RETURN = auto()
    ENABLE = auto()
    DONE = auto()


class Result(Enum):
    COMPLETE = auto()
    EXHAUSTED = auto()


def candidate_area(box):
    x, y = box[:2]
    left = max(0, x - 4)
    top = max(0, y - 105)
    right = min(1279, x + 85)
    bottom = min(719, y - 13)
    if right <= left or bottom <= top:
        raise ValueError('Invalid candidate card')
    return left, top, right - left, bottom - top


def fodder_count(tick):
    if not tick.match(locator(FODDER_EDITOR, '标题')):
        return None
    text = tick.match(locator(FODDER_EDITOR, '候补人数')).text or ''
    found = re.fullmatch(r'([0-9]+)\s*/\s*50', text.strip())
    if found:
        count = int(found[1])
        if count <= EXPLORATION_FODDER_LIMIT:
            return count


def rotation_enabled(tick):
    on = bool(tick.match(locator(ROTATION, '已开启自动轮换')))
    off = bool(tick.match(locator(ROTATION, '未开启自动轮换')))
    if on != off:
        return on


class FodderReplacement:
    def __init__(self, mode, limit=EXPLORATION_FODDER_LIMIT):
        self.mode = mode
        self.limit = limit
        self.stage = Stage.OPEN
        self.original = None
        self.count = None
        self.slides = 0
        self.next_scan = 0
        self.pending_max = 0
        self.last_added = None
        self.add_since = None
        self.skip_candidates = 0
        self.result = None

    def __call__(self, tick):
        if self.stage is Stage.DONE:
            return DONE
        if self.stage in (Stage.OPEN, Stage.REOPEN):
            if click(tick, ROTATION, '轮换设置'):
                self.stage = Stage.READ if self.stage is Stage.OPEN else Stage.VERIFY_SAVE
        elif self.stage is Stage.READ:
            self._read(tick)
        elif self.stage is Stage.FOCUS:
            if tick.match(locator(FODDER_EDITOR, '候补已选')) and click(tick, FODDER_EDITOR, '全部'):
                self.stage = Stage.FILTER
        elif self.stage is Stage.FILTER:
            if click(tick, FODDER_EDITOR, FODDER_FILTERS[self.mode][0]):
                self.stage = Stage.FILL
        elif self.stage is Stage.FILL:
            self._fill(tick)
        elif self.stage is Stage.ADD:
            self._confirm_add(tick)
        elif self.stage is Stage.VERIFY_SAVE:
            if fodder_count(tick) == self.count and click(tick, FODDER_EDITOR, '关闭'):
                self.stage = Stage.RETURN
        elif self.stage is Stage.RETURN:
            if tick.match(locator(ROTATION, '轮换设置')):
                if self.count:
                    enabled = rotation_enabled(tick)
                    if enabled is True:
                        self.result = Result.COMPLETE
                    elif enabled is False and click(tick, ROTATION, '未开启自动轮换'):
                        self.stage = Stage.ENABLE
                else:
                    self.result = Result.EXHAUSTED
                if self.result is not None:
                    self.stage = Stage.DONE
        elif self.stage is Stage.ENABLE:
            if rotation_enabled(tick) is True:
                self.result = Result.COMPLETE
                self.stage = Stage.DONE
        return CONTINUE

    def _read(self, tick):
        count = fodder_count(tick)
        if count is None:
            return
        self.original = self.count = count
        if self.mode == 'saved' or count >= self.limit:
            self._close(tick)
        elif tick.match(locator(FODDER_EDITOR, '候补已选')):
            self.stage = Stage.FOCUS
        elif tick.click_area((705, 376, 28, 17)):  # Blank lower margin inside the reserve pane.
            self.stage = Stage.FOCUS
        else:
            raise RuntimeError('探索候补区域点击失败')

    def _close(self, tick):
        edited = self.count > self.original
        if click(tick, FODDER_EDITOR, '狗粮确定' if edited else '关闭'):
            self.stage = Stage.REOPEN if edited else Stage.RETURN

    def _fill(self, tick):
        selected = FODDER_FILTERS[self.mode][1]
        if now(tick) < self.next_scan or not tick.match(locator(FODDER_EDITOR, selected)):
            return
        if not tick.match(locator(FODDER_EDITOR, '候补已选')) or fodder_count(tick) != self.count:
            return
        if self.count >= self.limit:
            self._close(tick)
            return
        candidates = boxes(tick.match(locator(FODDER_EDITOR, '狗粮未选择图色')))
        if candidates and self.skip_candidates < len(candidates):
            left, top, width, height = candidate_area(candidates[self.skip_candidates])
            point = (left + width // 2, top + height // 2)
            self.pending_max = FODDER_BATCH_SIZE if self.limit - self.count >= FODDER_BATCH_SIZE else 1
            duration = 900 if self.pending_max > 1 else None
            if not tick.click(point, duration=duration):
                raise RuntimeError('探索候补式神点击失败')
            self.last_added = None
            self.add_since = now(tick)
            self.stage = Stage.ADD
            return
        if self.slides >= FODDER_SCROLLS:
            self._close(tick)
            return
        if not tick.swipe([(1025, 584), (204, 584)], duration=520):
            raise RuntimeError('探索候补列表滑动失败')
        self.slides += 1
        self.skip_candidates = 0
        self.next_scan = now(tick) + 500

    def _confirm_add(self, tick):
        count = fodder_count(tick)
        if count is None or count <= self.count:
            self.last_added = None
            if self.add_since is not None and now(tick) - self.add_since >= 2500:
                self.skip_candidates += 1
                self.add_since = None
                self.stage = Stage.FILL
            return
        if count > self.count + self.pending_max:
            raise RuntimeError('探索候补人数增幅超出预期')
        if count == self.count + self.pending_max or count == self.last_added:
            self.count = count
            self.slides = 0
            self.skip_candidates = 0
            self.add_since = None
            self.stage = Stage.FILL
        self.last_added = count
