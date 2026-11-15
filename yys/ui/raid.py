"""Immutable cell-specific locators; never mutate a shared locator's ROI."""
from copy import deepcopy
from maaplus import UI
from . import GROUPS, locator
from ..decisions.raid import Cell


def rectangles(group, key):
    return tuple((x, y, right - x, bottom - y) for x, y, right, bottom in GROUPS[group].DATA[key])


PERSONAL_AREAS = rectangles('个人突破', '个人突破矩阵')
GUILD_AREAS = rectangles('寮突', '寮突挑战矩阵')
GUILD_STATUS_AREAS = rectangles('寮突', '寮突失败矩阵')


def cell_ui(name, areas, defeated, failed):
    definitions = {}
    for index, area in enumerate(areas):
        for status, source in (('defeated', defeated), ('failed', failed)):
            marker = deepcopy(source)
            marker.roi = area
            definitions[f'{status}_{index}'] = marker
    return type(name, (UI,), definitions)


# The old personal JSON has no failure stamp. Reuse the same game's failure
# artwork from 寮突, restricted to each personal cell; positive remains unverified
# until a real failed target is captured.
PersonalCells = cell_ui('PersonalCells', PERSONAL_AREAS,
                        locator('个人突破', '个突_已突破'), locator('寮突', '寮突失败'))
GuildCells = cell_ui('GuildCells', GUILD_STATUS_AREAS,
                     locator('寮突', '寮突_已突破'), locator('寮突', '寮突失败'))


def read_cells(tick, guild=False):
    ui = GuildCells if guild else PersonalCells
    count = 8 if guild else 9
    cells = []
    for index in range(count):
        if tick.match(getattr(ui, f'defeated_{index}')):
            cells.append(Cell.DEFEATED)
        elif tick.match(getattr(ui, f'failed_{index}')):
            cells.append(Cell.FAILED)
        else:
            cells.append(Cell.AVAILABLE)
    return tuple(cells)
