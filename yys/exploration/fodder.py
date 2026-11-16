"""Opt-in legacy candidate replacement. Never used by safe live verification."""
from enum import Enum, auto
from maaplus import CONTINUE, DONE
from ..ui import locator, click


class Stage(Enum):
    OPEN = auto()
    CANDIDATES = auto()
    FILTER = auto()
    MATERIAL = auto()
    FILL = auto()
    CONFIRM = auto()
    CLOSE = auto()
    DONE = auto()


class Choice(Enum):
    PRESS = auto()
    SWIPE = auto()
    CONFIRM = auto()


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


def choose_candidate(count, full, attempts, slides):
    if min(count, attempts, slides) < 0:
        raise ValueError('Candidate counts cannot be negative')
    if full or attempts >= 10 or slides >= 10:
        return Choice.CONFIRM
    return Choice.PRESS if count else Choice.SWIPE


class FodderReplacement:
    def __init__(self, material):
        if material not in ('n', 'material'):
            raise ValueError('Fodder replacement requires explicit n/material')
        self.material = material
        self.stage = Stage.OPEN
        self.attempts = 0
        self.slides = 0
        self.result = Result.COMPLETE

    def __call__(self, tick):
        if self.stage is Stage.DONE:
            return DONE
        if self.stage is Stage.OPEN:
            if tick.match(locator('explore_map', '式神录')):
                tick.click_area((42, 646, 46, 50))
                self.stage = Stage.CANDIDATES
        elif self.stage is Stage.CANDIDATES:
            if tick.match(locator('explore_fodder', '一键清空')):
                tick.click_area((487, 171, 646, 211))
                self.stage = Stage.FILTER
        elif self.stage is Stage.FILTER:
            if click(tick, 'explore_fodder', '全部'):
                self.stage = Stage.MATERIAL
        elif self.stage is Stage.MATERIAL:
            if click(tick, '探索', 'N卡' if self.material == 'n' else '素材'):
                self.stage = Stage.FILL
        elif self.stage is Stage.FILL:
            self._fill(tick)
        elif self.stage is Stage.CONFIRM:
            if click(tick, 'explore_fodder', '狗粮确定'):
                self.stage = Stage.CLOSE
        elif self.stage is Stage.CLOSE:
            if tick.match(locator('explore_map', '式神录')):
                if self.result is Result.COMPLETE:
                    tick.click_area((102, 645, 52, 49))
                else:
                    tick.click_area((1158, 61, 30, 28))
                self.stage = Stage.DONE
        return CONTINUE

    def _fill(self, tick):
        full = bool(tick.match(locator('explore_fodder', '数量满')))
        candidates = tick.match(locator('explore_fodder', '狗粮未选择图色')).boxes
        action = choose_candidate(len(candidates), full, self.attempts, self.slides)
        if action is Choice.CONFIRM:
            self.result = Result.COMPLETE if full else Result.EXHAUSTED
            self.stage = Stage.CONFIRM
        elif action is Choice.SWIPE:
            tick.swipe([(1025, 584), (204, 584)], duration=1000)
            self.slides += 1
            self.attempts += 1
        else:
            left, top, width, height = candidate_area(candidates[0])
            point = (left + width // 2, top + height // 2)
            tick.click(point, duration=900)
            self.attempts += 1
