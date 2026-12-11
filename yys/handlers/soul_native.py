"""Read the native filter controls and keep batch selection tied to observed items."""
import re
from dataclasses import dataclass
from hashlib import sha256

import numpy as np

from ..settings.daily import (
    SOUL_FILTER_LEVELS,
    SOUL_FILTER_POSITIONS,
    SOUL_FILTER_STARS,
)
from ..steps import ocr_rows
from ..ui.screens.inventory.soul_inventory import SoulNativeUI as UI

FILTER_AREAS = {
    label: (718 + index * 64, row, 64, height)
    for labels, row, height in (
        (SOUL_FILTER_POSITIONS, 294, 58), (SOUL_FILTER_STARS, 360, 59), (SOUL_FILTER_LEVELS, 426, 60),
    )
    for index, label in enumerate(labels)
}

_COLUMNS = (88, 206, 324, 441)
_ROWS = (156, 280, 404, 528)
_WIDTH = 110
_PAGE_LIMIT = len(_COLUMNS) * (len(_ROWS) - 1)
_OFFER_COLUMNS = (86, 204, 322, 439)
_OFFER_ROWS = (177, 301, 425)
_LEVELS = {label: range(first, min(first+3, 16)) for label, first in zip(SOUL_FILTER_LEVELS, range(0, 16, 3))}


@dataclass(frozen=True)
class GridSoul:
    position: int
    level: int
    stars: int | None
    portrait: bytes

    @property
    def name(self):
        row, column = divmod(self.position, len(_COLUMNS))
        return f'第{row + 1}行第{column + 1}格 · {self.stars}星 +{self.level}'

    @property
    def fingerprint(self):
        return sha256(self.portrait).hexdigest()[:16]


def filter_state(tick):
    if not (tick.match(UI.御魂标题) and tick.match(UI.整理已选) and tick.match(UI.筛选已选)):
        return None
    if not hasattr(tick.image, 'shape') or tick.image.shape[:2] != (720, 1280):
        return None
    from numpy import median

    active = set()
    for label, (x, y, _width, _height) in FILTER_AREAS.items():
        # Empty patches of the actual chips, above their glyphs.
        blue, green, red = median(tick.image[y+7:y+11, x+7:x+14].reshape(-1, 3), axis=0)
        if 191 <= red <= 214 and 164 <= green <= 184 and 132 <= blue <= 153:
            active.add(label)
        elif not (130 <= red <= 155 and 113 <= green <= 138 and 95 <= blue <= 122):
            return None
    return frozenset(active)


def has_protected_souls(tick):
    return any(tick.match(marker) for marker in (UI.格内锁定, UI.格内方案中, UI.格内方案中红框))


def star_count(image, area, *, centered=False):
    x, y, width, height = area
    blue, green, red = image[y:y+height, x:x+width].astype(np.int16).transpose(2, 0, 1)
    orange = (red > 145) & (red - green > 40) & (green - blue > 25) & (blue < 95)
    columns = np.flatnonzero(orange.sum(axis=0) >= 4)
    symbols = np.split(columns, np.where(np.diff(columns) > 1)[0] + 1)
    if not 1 <= len(symbols) <= 6 or any(not 9 <= len(run) <= 13 for run in symbols):
        return None
    if any(not 12 <= right[0] - left[0] <= 16 for left, right in zip(symbols, symbols[1:])):
        return None
    if centered:
        if abs((columns[0] + columns[-1]) / 2 - width / 2) > 3:
            return None
    elif not 8 <= columns[0] <= 12:
        return None
    return len(symbols)


def grid_stars(tick, x, y):
    return star_count(tick.image, (x + 5, y + 90, 96, 22), centered=True)
    return None


def named_scheme(tick, name):
    if not (tick.match(UI.御魂标题) and tick.match(UI.方案已选)):
        return None
    names = [box for text, box in ocr_rows(tick.match(UI.方案行)) if text == name]
    if len(names) != 1:
        return None
    _, y, _, height = names[0]
    matches = [int(text) for text, (_x, top, _width, h) in ocr_rows(tick.match(UI.方案件数))
               if abs(y + height / 2 - top - h / 2) <= 16 and re.fullmatch(r'[0-9]{1,5}', text)]
    if len(matches) == 1:
        return matches[0]


def native_grid(tick, *, checked):
    """Read each full card and verify the rest of the viewport is empty."""
    if not (tick.match(UI.御魂标题) and tick.match(UI.整理已选) and tick.match(UI.待整理已选)):
        return None
    if has_protected_souls(tick) or not hasattr(tick.image, 'shape') or tick.image.shape[:2] != (720, 1280):
        return None
    if not tick.match(UI.全选已勾 if checked else UI.全选未勾):
        return None
    checks = tick.match(UI.格内勾选).boxes
    if bool(checks) != checked:
        return None
    fields = ocr_rows(tick.match(UI.格内字段))
    if any(text == '方案中' for text, _ in fields):
        return None
    from numpy import ptp

    occupied = []
    for row, y in enumerate(_ROWS):
        for column, x in enumerate(_COLUMNS):
            tile = tick.image[y+24:y+82, x+21:x+86]
            # Empty cells are a uniform panel. Refuse partial or unknown artwork, including
            # the bottom row whose stars are clipped by the persistent action bar.
            flat = int(ptp(tile, axis=(0, 1)).max()) <= 3
            if flat:
                continue
            position = row * len(_COLUMNS) + column
            if position != len(occupied) or position >= _PAGE_LIMIT:
                return None
            levels = [int(text[1:]) for text, (left, top, _w, _h) in fields
                      if x - 4 <= left <= x + 19 and y - 6 <= top <= y + 11
                      and re.fullmatch(r'[+＋](?:[0-9]|1[0-5])', text)]
            right = x + _WIDTH
            matching_checks = [box for box in checks if x + 58 <= box[0] <= right and y - 3 <= box[1] <= y + 12]
            if len(levels) != 1 or len(matching_checks) != int(checked):
                return None
            stars = None
            if not checked:
                stars = grid_stars(tick, x, y)
                if stars is None:
                    return None
            portrait = tick.image[y+45:y+82, x+30:x+75].mean(axis=2).astype('uint8').tobytes()
            occupied.append(GridSoul(position, levels[0], stars, portrait))
    if checked and len(occupied) != len(checks):
        return None
    return tuple(occupied)


def same_grid(before, after):
    """Match the same ordered slots even when a selection adds a cyan overlay."""
    if not before or not after or len(before) != len(after):
        return False
    import numpy as np

    for left, right in zip(before, after):
        if (left.position, left.level) != (right.position, right.level):
            return False
        if right.stars is not None and left.stars != right.stars:
            return False
        first = np.frombuffer(left.portrait, dtype=np.uint8)
        second = np.frombuffer(right.portrait, dtype=np.uint8)
        if first.shape != second.shape or first.std() < 10 or second.std() < 10:
            return False
        if np.corrcoef(first, second)[0, 1] < .88:
            return False
    return True


def offer_scene(tick):
    return bool(tick.match(UI.御魂标题) and tick.match(UI.奉纳已选) and tick.match(UI.奉纳弃置已选)
                and not tick.match(UI.贪吃鬼小屋))


def offer_area(position):
    row, column = divmod(position, len(_OFFER_COLUMNS))
    x, y = _OFFER_COLUMNS[column], _OFFER_ROWS[row]
    return x + 30, y + 46, 44, 35


def _offer_portrait(tick, position):
    x, y, width, height = offer_area(position)
    return tick.image[y:y+height, x:x+width].mean(axis=2).astype('uint8').tobytes()


def _offer_positions(boxes):
    return frozenset(row * len(_OFFER_COLUMNS) + column
                     for row, y in enumerate(_OFFER_ROWS) for column, x in enumerate(_OFFER_COLUMNS)
                     if any(x + 59 <= left <= x + 95 and y - 7 <= top <= y + 12 for left, top, *_ in boxes))


def offer_candidates(tick, config):
    if not offer_scene(tick) or not tick.match(UI.奉纳零件) or tick.match(UI.奉纳单件已勾):
        return None
    if not hasattr(tick.image, 'shape') or tick.image.shape[:2] != (720, 1280) or has_protected_souls(tick):
        return None
    stars = {int(chip[0]) for chip in config.native_filters if chip in SOUL_FILTER_STARS}
    levels = set().union(*(_LEVELS[chip] for chip in config.native_filters if chip in _LEVELS))
    if not stars:
        return None
    fields = ocr_rows(tick.match(UI.奉纳格内字段))
    if any(text == '方案中' for text, _ in fields):
        return None
    discarded = _offer_positions(tick.match(UI.奉纳弃置徽标).boxes)
    candidates = []
    for position in sorted(discarded):
        row, column = divmod(position, len(_OFFER_COLUMNS))
        x, y = _OFFER_COLUMNS[column], _OFFER_ROWS[row]
        enhancement = [int(text[1:]) for text, (left, top, _w, _h) in fields
                       if x - 4 <= left <= x + 19 and y - 6 <= top <= y + 11
                       and re.fullmatch(r'[+＋](?:[0-9]|1[0-5])', text)]
        rank = grid_stars(tick, x, y)
        if len(enhancement) != 1 or rank not in stars or rank > config.max_stars:
            continue
        level, = enhancement
        if levels and level not in levels:
            continue
        candidates.append(GridSoul(position, level, rank, _offer_portrait(tick, position)))
    return tuple(candidates)


def checked_offer_cards(tick):
    if not offer_scene(tick):
        return None
    boxes = tick.match(UI.奉纳单件已勾).boxes
    positions = _offer_positions(boxes)
    return positions if len(positions) == len(boxes) else None


def unselected_offer_card(tick, target, selected):
    if checked_offer_cards(tick) != selected or has_protected_souls(tick):
        return None
    if target.position not in _offer_positions(tick.match(UI.奉纳弃置徽标).boxes):
        return None
    row, column = divmod(target.position, len(_OFFER_COLUMNS))
    if grid_stars(tick, _OFFER_COLUMNS[column], _OFFER_ROWS[row]) != target.stars:
        return None
    current = GridSoul(target.position, target.level, target.stars, _offer_portrait(tick, target.position))
    return offer_area(target.position) if same_grid((target,), (current,)) else None


def offer_preview(tick, batch):
    if checked_offer_cards(tick) != {item.position for item in batch} or has_protected_souls(tick):
        return None
    if not (tick.match(UI.奉纳详情已弃置) and tick.match(UI.奉纳详情未锁) and tick.match(UI.原生奉纳可按)):
        return None
    name = tick.match(UI.奉纳名称).text
    tile = batch[-1]
    if not name or star_count(tick.image, (671, 280, 111, 30)) != tile.stars:
        return None
    position = tick.match(UI.奉纳详情位置).text
    current = [GridSoul(item.position, item.level, item.stars, _offer_portrait(tick, item.position)) for item in batch]
    detail = tick.image[270:305, 611:655].mean(axis=2).astype('uint8').tobytes()
    preview = GridSoul(tile.position, tile.level, tile.stars, detail)
    if same_grid(batch, current) and same_grid((tile,), (preview,)):
        return name, position[0].replace('参', '叁') if position else ''
    return None
