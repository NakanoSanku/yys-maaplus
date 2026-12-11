"""寮突破对手列表。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import GUILD_BREAKTHROUGH_TAB

SCREEN_ID = 'guild_board'
SCREEN_NAME = '寮突破对手列表'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ('tests/fixtures/live/guild/expected.json',)
RAID_COUNT_PATTERN = r'([0-9]{1,3})\s*/\s*([0-9]{1,3})'
RECOVERY_POPUP = (SCREEN_ID, '次数恢复提示')
RECOVERY_INFO = (339, 565, 26, 26)
# Empty panel margin outside the tooltip and all interactive controls.
RECOVERY_DISMISS = (380, 454, 15, 15)

class GuildBoardUI(UI):
    寮突失败 = JTemplateMatch(template=['突破/寮突/寮突失败.png'], roi=(646, 136, 434, 521), threshold=[.88])
    寮突 = JTemplateMatch(template=['突破/寮突/寮突.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    寮突破 = JTemplateMatch(template=['突破/寮突/寮突破.png'], roi=(144, 544, 184, 54), threshold=[0.8])
    寮突位置 = JTemplateMatch(template=['突破/寮突/寮突位置.png'], roi=(1016, 351, 79, 74), threshold=[0.8])
    寮突一 = GUILD_BREAKTHROUGH_TAB
    达摩 = JCustomRecognition(roi=(503, 530, 224, 151), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/达摩.png'], 'thresholds': [0.8], 'tolerance': 80, 'samples': 1, 'ratio': 0.7})
    击败无次数 = JTemplateMatch(template=['突破/寮突/击败无次数.png'], roi=(145, 526, 235, 119), threshold=[0.9])
    寮突_已突破 = JTemplateMatch(template=['突破/已突破.png'], roi=(0, 0, 1280, 720), threshold=[0.6])

LOCATORS = GuildBoardUI.locators()

LEGACY = {('寮突', '击败无次数'): '击败无次数',
 ('寮突', '寮突'): '寮突',
 ('寮突', '寮突_已突破'): '寮突_已突破',
 ('寮突', '寮突一'): '寮突一',
 ('寮突', '寮突位置'): '寮突位置',
 ('寮突', '寮突失败'): '寮突失败',
 ('寮突', '寮突破'): '寮突破',
 ('寮突', '达摩'): '达摩'}

CLICK_AREAS = {}

DATA = {('寮突', '寮突失败矩阵'): [[663, 128, 755, 236],
                    [1003, 131, 1088, 233],
                    [667, 261, 751, 372],
                    [1002, 264, 1091, 366],
                    [670, 403, 751, 501],
                    [1008, 403, 1088, 498],
                    [667, 536, 751, 633],
                    [1005, 531, 1092, 638]],
 ('寮突', '寮突挑战矩阵'): [[513, 140, 743, 262],
                    [856, 141, 1080, 259],
                    [511, 276, 742, 394],
                    [851, 276, 1079, 397],
                    [512, 412, 742, 531],
                    [849, 412, 1079, 531],
                    [510, 547, 742, 643],
                    [848, 546, 1082, 647]]}

# BEGIN SCREEN CUSTOMIZATIONS

from copy import deepcopy
from dataclasses import replace

# On a known card the leading edge of the broken-arrow stamp can score below its
# wider central stroke. The broader board scan needs a stronger match because it
# also sees medals between these narrow card-corner regions.
CELL_FAILURE_MARKER = replace(GuildBoardUI.寮突失败, threshold=[.8])
GUILD_AREAS = tuple((x, y, r-x, b-y) for x, y, r, b in DATA['寮突', '寮突挑战矩阵'])
GUILD_STATUS_AREAS = tuple((x, y, r-x, b-y) for x, y, r, b in DATA['寮突', '寮突失败矩阵'])
_cells = {}
for index, area in enumerate(GUILD_STATUS_AREAS):
    for status, source in (('defeated', GuildBoardUI.寮突_已突破), ('failed', CELL_FAILURE_MARKER)):
        marker = deepcopy(source)
        marker.roi = area
        _cells[f'{status}_{index}'] = marker
GuildCells = type('GuildCells', (UI,), _cells)
LOCATORS.update({f'cell_{key}':value for key,value in GuildCells.locators().items()})

# The list clips cards to this viewport while scrolling. The light and dark
# card corners are visible independently of the avatar or player's name.
class GuildCardUI(UI):
    左列亮卡 = JTemplateMatch(template=['突破/寮突/亮卡左上角.png'], roi=(415, 131, 32, 519), threshold=[0.84])
    # After scrolling, right-column corners on the settled board can score near 0.82.
    右列亮卡 = JTemplateMatch(template=['突破/寮突/亮卡左上角.png'], roi=(752, 131, 32, 519), threshold=[0.80])
    左列暗卡 = JTemplateMatch(template=['突破/寮突/暗卡左上角.png'], roi=(415, 131, 32, 519), threshold=[0.84])
    右列暗卡 = JTemplateMatch(template=['突破/寮突/暗卡左上角.png'], roi=(752, 131, 32, 519), threshold=[0.84])

LOCATORS.update(GuildCardUI.locators())

class GuildBoardReadUI(UI):
    # The left panel's 击败次数 shows remaining win quota / capacity (0/6 when empty).
    # The separate 突破进度 bar represents defeated opponents.
    击败次数 = JOCR(roi=(267, 558, 60, 37), expected=[rf'^{RAID_COUNT_PATTERN}$'], threshold=0.75, only_rec=True)
    已攻破 = JOCR(roi=(195, 166, 129, 82), expected=['^已攻破$'], threshold=0.55)
    击败次数说明 = JOCR(roi=(153, 554, 124, 40), expected=[r'^击败次数\s*[:：]?$'], threshold=0.60, only_rec=True)
    次数恢复提示 = JTemplateMatch(template=['live/guild_recovery_tooltip.png'], roi=(223, 486, 153, 33),
                              threshold=[0.90])
    下一次数恢复 = JOCR(roi=(226, 490, 234, 26), expected=[r'^下一次数恢复\s*\d{2}[:：]\d{2}[:：]\d{2}$'],
                     threshold=0.60, only_rec=True)

LOCATORS.update(GuildBoardReadUI.locators())
CLICK_AREAS['击败次数说明'] = RECOVERY_INFO
CLICK_AREAS['次数恢复提示'] = RECOVERY_DISMISS

LOCATORS['寮突_已突破'].roi = (395, 117, 716, 542)

def _board_stamp(marker, template, left):
    if (type(marker) is not JTemplateMatch or marker.template != [template]
            or marker.roi_offset not in ((0, 0, 0, 0), [0, 0, 0, 0])
            or not isinstance(marker.roi, (tuple, list)) or len(marker.roi) != 4):
        return marker
    x, y, width, height = marker.roi
    if not x < left < x + width:
        return marker
    return replace(marker, roi=(left, y, x + width - left, height))

class GuildStampUI(UI):
    # The board accepts stamp positions from x=660 in the left column.
    # Keep one full template width before that boundary for nearby peaks.
    已突破印章 = _board_stamp(LOCATORS['寮突_已突破'], '突破/已突破.png', 604)
    失败印章 = _board_stamp(LOCATORS['寮突失败'], '突破/寮突/寮突失败.png', 646)
