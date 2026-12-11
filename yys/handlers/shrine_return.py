"""Preview one positively identified level-one R card without submitting a return."""
import re
from dataclasses import dataclass, replace

from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import stable_reading
from ..ui.screens.inventory.shikigami_return import ShrineReturnUI as UI
from .common import Handler, Status, navigate

PROTECTED_RARITIES = frozenset({'UR', 'SP', 'SSR'})


@dataclass(frozen=True)
class ShikigamiCandidate:
    rarity: str
    level: int | None
    locked: bool | None
    name: str = ''


def return_eligible(candidate, sr_allowlist=()):
    if (candidate.rarity in PROTECTED_RARITIES or candidate.locked is not False
            or type(candidate.level) is not int or candidate.level != 1):
        return False
    return candidate.rarity in ('N', 'R') or (
        candidate.rarity == 'SR' and bool(candidate.name) and candidate.name in sr_allowlist)


def selection_count(tick):
    hit = tick.match(UI.已选张数)
    if hit and (match := re.fullmatch(r'已选\s*([0-9]{1,3})\s*张', hit.text or '')):
        return int(match[1])
    return None


_PREVIEW_PORTRAIT = (604, 209, 66, 83)


def _portrait(tick, area):
    x, y, width, height = area
    return tick.image[y:y + height, x:x + width].tobytes()


def _blue_border(tick, x):
    strip = tick.image[520:630, x:x + 4]
    if strip.shape != (110, 4, 3):
        return False
    return any(((column[:, 0] > 140) & (column[:, 1] > 75) & (column[:, 2] < 120)).mean() > .9
               for column in strip.transpose(1, 0, 2))


def visible_r_candidate(tick):
    if not (tick.match(UI.神龛标题) and tick.match(UI.返魂已选) and tick.match(UI.R筛选已选)
            and tick.match(UI.展开已选)) or selection_count(tick) != 0 or tick.match(UI.稀有度R选项):
        return None
    locks = tick.match(UI.锁定图标).boxes
    for left, top, _width, _height in tick.match(UI.一级标识).boxes:
        # The leftmost card can stand for an entire stack, even with 展开 active.
        if not 260 <= left <= 1110 or not 480 <= top <= 493 or not _blue_border(tick, left - 6):
            continue
        locked = any(left <= x <= left + 115 for x, *_rest in locks)
        if return_eligible(ShikigamiCandidate('R', 1, locked)):
            area = left + 15, top + 40, 66, 83
            return area, _portrait(tick, area)
    return None


def matching_r_preview(tick, portrait):
    if not (tick.match(UI.神龛标题) and tick.match(UI.R筛选已选) and tick.match(UI.预览一级)
            and tick.match(UI.取消预览)) or selection_count(tick) != 1:
        return None
    preview_lock = replace(UI.锁定图标, roi=(658, 159, 43, 38))
    if not return_eligible(ShikigamiCandidate('R', 1, bool(tick.match(preview_lock)))):
        return None
    import numpy as np

    actual = np.frombuffer(_portrait(tick, _PREVIEW_PORTRAIT), dtype=np.uint8)
    expected = np.frombuffer(portrait, dtype=np.uint8)
    if actual.size and actual.size == expected.size:
        delta = np.abs(actual.astype(np.int16) - expected)
        if delta.mean() <= 15:
            return True
    return None


class ShrineReturnHandler(Handler):
    def start(self, s, run):
        timeout = self.settings.wait_timeout_ms
        yield from navigate(s, self.navigator, Scene.SHIKIGAMI_RETURN, timeout)
        result = yield from self.preview(s, timeout)
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
        return result

    def preview(self, s, timeout):
        count = yield from stable_reading(s, selection_count, timeout)
        if count != 0:
            return self.finish(Status.SKIPPED, '神龛须核对为零张选中，保留当前选择')
        if not s.tick.match(UI.R筛选已选) or s.tick.match(UI.稀有度R选项):
            if (not s.tick.match(UI.稀有度R选项)
                    and not (yield from self.press(s, (UI.全部筛选, UI.当前稀有度), timeout))):
                return self.finish(Status.SKIPPED, '未核对到神龛稀有度入口')
            if not (yield from self.press(s, UI.稀有度R选项, timeout)):
                return self.finish(Status.SKIPPED, '未核对到神龛的 R 筛选')
        if not (yield from stable_reading(s, lambda tick: tick.match(UI.R筛选已选).box, timeout)):
            return self.finish(Status.SKIPPED, '未确认 R 筛选已经启用')
        if not s.tick.match(UI.展开已选) and not (yield from self.press(s, UI.展开, timeout)):
            return self.finish(Status.SKIPPED, '未核对到式神卡片的展开状态')
        candidate = yield from stable_reading(s, visible_r_candidate, timeout)
        if candidate is None:
            return self.finish(Status.SKIPPED, '当前页面没有可预览的未锁定一级 R 卡')
        area, portrait = candidate
        if not s.tick.click_area(area):
            return self.finish(Status.SKIPPED, '未能选中已核对的一级 R 卡')
        yield CONTINUE
        checked = yield from stable_reading(s, lambda tick: matching_r_preview(tick, portrait), timeout)
        if not (yield from self.press(s, UI.取消预览, timeout)):
            raise RuntimeError('未确认神龛取消按钮，需在游戏内核对预览')
        if (yield from stable_reading(s, selection_count, timeout)) != 0:
            raise RuntimeError('神龛预览取消后未核对为零张')
        if not checked:
            return self.finish(Status.SKIPPED, '未核对到与原卡一致的预览，已撤销选择')
        return self.finish(reason='已核对一张未锁定一级 R 卡并取消预览', previewed=True, candidate_count=1)

    @staticmethod
    def press(s, markers, timeout):
        choices = markers if isinstance(markers, tuple) else (markers,)
        action = yield from stable_reading(s, lambda tick: next((box for marker in choices
                                          if (box := tick.match(marker).box)), None), timeout)
        if action is None:
            return False
        if not s.tick.click_area(action):
            return False
        yield CONTINUE
        return True
