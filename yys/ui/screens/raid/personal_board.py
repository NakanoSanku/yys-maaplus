"""个人突破九宫格。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'personal_board'
SCREEN_NAME = '个人突破九宫格'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ('tests/fixtures/live/personal/expected.json',)


class PersonalBoardUI(UI):
    jb55 = JTemplateMatch(template=['突破/个人突破/55级.png'], roi=(154, 167, 707, 305), threshold=[0.8])
    jb56 = JTemplateMatch(template=['突破/个人突破/56级.png'], roi=(154, 167, 707, 305), threshold=[0.8])
    jb57 = JTemplateMatch(template=['突破/个人突破/57级.png'], roi=(154, 167, 707, 305), threshold=[0.8])
    jb58 = JTemplateMatch(template=['突破/个人突破/58级.png'], roi=(154, 167, 707, 305), threshold=[0.8])
    jb59 = JTemplateMatch(template=['突破/个人突破/59级.png'], roi=(154, 167, 707, 305), threshold=[0.8])
    jb60 = JTemplateMatch(template=['突破/个人突破/60级.png'], roi=(154, 167, 707, 305), threshold=[0.8])
    刷新 = JTemplateMatch(template=['突破/个人突破/刷新.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    达摩 = JCustomRecognition(roi=(587, 591, 55, 56), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/达摩.png'], 'thresholds': [0.85], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    个人突破_寮突一 = JCustomRecognition(roi=(1183, 202, 90, 310), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/寮突/寮突一.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    个突_已突破 = JTemplateMatch(template=['突破/已突破.png'], roi=(377, 144, 756, 398), threshold=[0.7])
    清理御魂_个人突破 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/个人突破/个人突破.png'], 'thresholds': [0.9], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    进入突破界面_个人突破 = JTemplateMatch(template=['突破/个人突破/个人突破.png'], roi=(789, 555, 156, 81), threshold=[0.8])
    个人突破一 = JTemplateMatch(template=['突破/个人突破/个人突破一.png'], roi=(1183, 202, 90, 310), threshold=[0.9])
    寮突 = JTemplateMatch(template=['突破/寮突/寮突.png'], roi=(1183, 202, 90, 310), threshold=[0.8])
    进入突破界面_寮突一 = JCustomRecognition(roi=(1183, 202, 90, 310), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/寮突/寮突一.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})

LOCATORS = PersonalBoardUI.locators()

LEGACY = {('个人突破', 'jb55'): 'jb55',
 ('个人突破', 'jb56'): 'jb56',
 ('个人突破', 'jb57'): 'jb57',
 ('个人突破', 'jb58'): 'jb58',
 ('个人突破', 'jb59'): 'jb59',
 ('个人突破', 'jb60'): 'jb60',
 ('个人突破', '个突_已突破'): '个突_已突破',
 ('个人突破', '刷新'): '刷新',
 ('个人突破', '寮突一'): '个人突破_寮突一',
 ('个人突破', '达摩'): '达摩',
 ('清理御魂', '个人突破'): '清理御魂_个人突破',
 ('进入突破界面', '个人突破'): '进入突破界面_个人突破',
 ('进入突破界面', '个人突破一'): '个人突破一',
 ('进入突破界面', '寮突'): '寮突',
 ('进入突破界面', '寮突一'): '进入突破界面_寮突一'}

CLICK_AREAS = {}

METADATA = {'jb55': {'macMax': 8, 'region': [154, 167, 861, 472], 'template': './img/突破/个人突破/55级.bmp', 'threshold': 0.8},
 'jb56': {'macMax': 8, 'region': [154, 167, 861, 472], 'template': './img/突破/个人突破/56级.bmp', 'threshold': 0.8},
 'jb57': {'macMax': 8, 'region': [154, 167, 861, 472], 'template': './img/突破/个人突破/57级.bmp', 'threshold': 0.8},
 'jb58': {'macMax': 8, 'region': [154, 167, 861, 472], 'template': './img/突破/个人突破/58级.bmp', 'threshold': 0.8},
 'jb59': {'macMax': 8, 'region': [154, 167, 861, 472], 'template': './img/突破/个人突破/59级.bmp', 'threshold': 0.8},
 'jb60': {'macMax': 8, 'region': [154, 167, 861, 472], 'template': './img/突破/个人突破/60级.bmp', 'threshold': 0.8},
 '个人突破_寮突一': {'isColor': True,
              'region': [1183, 202, 1273, 512],
              'template': './img/突破/寮突/寮突一.bmp',
              'threshold': 0.8},
 '个人突破一': {'region': [1183, 202, 1273, 512], 'template': './img/突破/个人突破/个人突破一.bmp', 'threshold': 0.9},
 '个突_已突破': {'region': [377, 144, 1133, 542], 'template': './img/突破/已突破.bmp', 'threshold': 0.7},
 '刷新': {'template': './img/突破/个人突破/刷新.bmp'},
 '寮突': {'region': [1183, 202, 1273, 512], 'template': './img/突破/寮突/寮突.bmp', 'threshold': 0.8},
 '清理御魂_个人突破': {'isColor': True, 'template': './img/突破/个人突破/个人突破.bmp', 'threshold': 0.9},
 '达摩': {'isColor': True, 'region': [587, 591, 642, 647], 'template': './img/突破/达摩.bmp', 'threshold': 0.85},
 '进入突破界面_个人突破': {'region': [789, 555, 945, 636], 'template': './img/突破/个人突破/个人突破.bmp', 'threshold': 0.8},
 '进入突破界面_寮突一': {'colorMatchRatio': 0.5,
                'colorSampleCount': 9,
                'colorThreshold': 20,
                'disableGesture': True,
                'isColor': True,
                'region': [1183, 202, 1273, 512],
                'template': './img/突破/寮突/寮突一.bmp',
                'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('个人突破', '个人突破矩阵'): [[250, 144, 470, 270],
                      [570, 144, 800, 270],
                      [900, 144, 1130, 270],
                      [250, 280, 470, 405],
                      [570, 280, 800, 405],
                      [893, 280, 1130, 405],
                      [250, 420, 470, 540],
                      [570, 420, 800, 540],
                      [900, 420, 1130, 540]]}

# BEGIN SCREEN CUSTOMIZATIONS


from copy import deepcopy
from dataclasses import replace
from .guild_board import GuildBoardUI, RAID_COUNT_PATTERN

PERSONAL_AREAS = tuple((x, y, r-x, b-y) for x, y, r, b in DATA['个人突破', '个人突破矩阵'])
_cells = {}
for index, area in enumerate(PERSONAL_AREAS):
    # Same failure stamp, separately scoped to each personal cell; live positive unverified.
    for status, source in (('defeated', PersonalBoardUI.个突_已突破), ('failed', GuildBoardUI.寮突失败)):
        marker = deepcopy(source)
        marker.roi = area
        _cells[f'{status}_{index}'] = marker
PersonalCells = type('PersonalCells', (UI,), _cells)
LOCATORS.update({f'cell_{key}':value for key,value in PersonalCells.locators().items()})


class PersonalBoardReadUI(UI):
    刷新窄区 = replace(PersonalBoardUI.刷新, roi=(942, 547, 217, 100))
    突破券数量 = JOCR(roi=(1151, 15, 86, 34), expected=[rf'^{RAID_COUNT_PATTERN}$'], threshold=0.75, only_rec=True)


PersonalCardUI = type('PersonalCardUI', (UI,), {
    f'corner_{i + 1}': JTemplateMatch(template=['live/personal_board_card_corner.png'],
                                     roi=(142 + (i % 3) * 332, 139 + (i // 3) * 135, 30, 28), threshold=[0.84])
    for i in range(9)
})
PERSONAL_CARD_CORNERS = tuple(getattr(PersonalCardUI, f'corner_{i + 1}') for i in range(9))
LOCATORS.update({**PersonalBoardReadUI.locators(), **PersonalCardUI.locators()})


def opponent_name_pixels(tick):
    image = tick.image
    if getattr(image, 'shape', ())[:2] != (720, 1280):
        return None
    # The name text stays still while the opponent portraits and badges animate.
    return b''.join(image[y:y + 22, x:x + 115].tobytes()
                    for y in (174, 309, 444) for x in (250, 582, 914))


def refresh_button(tick):
    marker = LOCATORS['刷新']
    if marker == PersonalBoardUI.刷新 and (local := tick.match(PersonalBoardReadUI.刷新窄区)):
        return local
    return tick.match(marker)
