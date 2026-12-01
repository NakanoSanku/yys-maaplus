"""御灵挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'spirit_challenge'
SCREEN_NAME = '御灵挑战页'
SCENARIO = 'spirit'
SCENARIO_NAME = '御灵'
FIXTURES = ('tests/fixtures/live/spirit/expected.json',)


class SpiritChallengeUI(UI):
    御灵挑战按钮 = JTemplateMatch(template=['副本/御灵/御灵挑战按钮.png'], roi=(910, 520, 362, 194), threshold=[0.8])
    选择御灵一层 = JTemplateMatch(template=['副本/御灵/御灵挑战按钮.png'], roi=(910, 520, 362, 194), threshold=[0.8])
    选择御灵二层 = JTemplateMatch(template=['副本/御灵/御灵挑战按钮.png'], roi=(910, 520, 362, 194), threshold=[0.8])
    选择御灵三层 = JTemplateMatch(template=['副本/御灵/御灵挑战按钮.png'], roi=(910, 520, 362, 194), threshold=[0.8])
    御灵一层_已选择 = JCustomRecognition(roi=(78, 98, 167, 78), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#99371b', 'points': [[12, 23, '#8c2d17'], [15, 22, '#923924'], [30, 26, '#7b2b16'], [1, 0, '#99371c'], [4, 27, '#8f3117'], [22, 23, '#a55d4d'], [21, 22, '#aa6452'], [15, 16, '#f3e4d5'], [30, 18, '#802717']], 'tolerance': 15})
    御灵二层_已选择 = JCustomRecognition(roi=(76, 215, 153, 84), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#99371b', 'points': [[12, 23, '#8c2d17'], [15, 22, '#923924'], [30, 26, '#7b2b16'], [1, 0, '#99371c'], [4, 27, '#8f3117'], [22, 23, '#a55d4d'], [21, 22, '#aa6452'], [15, 16, '#f3e4d5'], [30, 18, '#802717']], 'tolerance': 15})
    御灵三层_已选择 = JCustomRecognition(roi=(79, 333, 173, 90), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#99371b', 'points': [[12, 23, '#8c2d17'], [15, 22, '#923924'], [30, 26, '#7b2b16'], [1, 0, '#99371c'], [4, 27, '#8f3117'], [22, 23, '#a55d4d'], [21, 22, '#aa6452'], [15, 16, '#f3e4d5'], [30, 18, '#802717']], 'tolerance': 15})
    御灵阵容解锁 = JTemplateMatch(template=['副本/御灵/御灵阵容解锁.png'], roi=(683, 636, 73, 78), threshold=[0.8])
    御灵阵容上锁 = JTemplateMatch(template=['副本/御灵/御灵阵容上锁.png'], roi=(683, 636, 73, 78), threshold=[0.8])
    御灵式神录 = JTemplateMatch(template=['副本/御灵/御灵式神录.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    御灵界面返回 = JTemplateMatch(template=['副本/御灵/御灵界面返回.png'], roi=(16, 4, 202, 69), threshold=[0.8])
    御灵预设 = JTemplateMatch(template=['阵容预设/御灵预设.png'], roi=(638, 533, 313, 137), threshold=[0.8])

LOCATORS = SpiritChallengeUI.locators()

LEGACY = {('御灵', '御灵一层_已选择'): '御灵一层_已选择',
 ('御灵', '御灵三层_已选择'): '御灵三层_已选择',
 ('御灵', '御灵二层_已选择'): '御灵二层_已选择',
 ('御灵', '御灵式神录'): '御灵式神录',
 ('御灵', '御灵挑战按钮'): '御灵挑战按钮',
 ('御灵', '御灵界面返回'): '御灵界面返回',
 ('御灵', '御灵阵容上锁'): '御灵阵容上锁',
 ('御灵', '御灵阵容解锁'): '御灵阵容解锁',
 ('御灵', '选择御灵一层'): '选择御灵一层',
 ('御灵', '选择御灵三层'): '选择御灵三层',
 ('御灵', '选择御灵二层'): '选择御灵二层',
 ('预设阵容', '御灵预设'): '御灵预设'}

CLICK_AREAS = {'选择御灵一层': (95, 119, 96, 31), '选择御灵三层': (99, 363, 117, 31), '选择御灵二层': (93, 239, 96, 36)}

METADATA = {'御灵一层_已选择': {'colorS': [[12, 23, '#8c2d17'],
                         [15, 22, '#923924'],
                         [30, 26, '#7b2b16'],
                         [1, 0, '#99371c'],
                         [4, 27, '#8f3117'],
                         [22, 23, '#a55d4d'],
                         [21, 22, '#aa6452'],
                         [15, 16, '#f3e4d5'],
                         [30, 18, '#802717']],
              'firstColor': '#99371b',
              'region': [78, 98, 245, 176],
              'template': '御灵一层已选择图色',
              'threshold': 15},
 '御灵三层_已选择': {'colorS': [[12, 23, '#8c2d17'],
                         [15, 22, '#923924'],
                         [30, 26, '#7b2b16'],
                         [1, 0, '#99371c'],
                         [4, 27, '#8f3117'],
                         [22, 23, '#a55d4d'],
                         [21, 22, '#aa6452'],
                         [15, 16, '#f3e4d5'],
                         [30, 18, '#802717']],
              'firstColor': '#99371b',
              'region': [79, 333, 252, 423],
              'template': '御灵三层已选择图色',
              'threshold': 15},
 '御灵二层_已选择': {'colorS': [[12, 23, '#8c2d17'],
                         [15, 22, '#923924'],
                         [30, 26, '#7b2b16'],
                         [1, 0, '#99371c'],
                         [4, 27, '#8f3117'],
                         [22, 23, '#a55d4d'],
                         [21, 22, '#aa6452'],
                         [15, 16, '#f3e4d5'],
                         [30, 18, '#802717']],
              'firstColor': '#99371b',
              'region': [76, 215, 229, 299],
              'template': '御灵二层已选择图色',
              'threshold': 15},
 '御灵式神录': {'region': [0, 0, 1280, 720], 'template': './img/副本/御灵/御灵式神录.bmp', 'threshold': 0.8},
 '御灵挑战按钮': {'region': [910, 520, 1272, 714], 'template': './img/副本/御灵/御灵挑战按钮.bmp', 'threshold': 0.8},
 '御灵界面返回': {'disableGesture': True,
            'region': [16, 4, 218, 73],
            'template': './img/副本/御灵/御灵界面返回.bmp',
            'threshold': 0.8},
 '御灵阵容上锁': {'region': [683, 636, 756, 714], 'template': './img/副本/御灵/御灵阵容上锁.bmp', 'threshold': 0.8},
 '御灵阵容解锁': {'disableGesture': True,
            'region': [683, 636, 756, 714],
            'template': './img/副本/御灵/御灵阵容解锁.bmp',
            'threshold': 0.8},
 '御灵预设': {'disableGesture': True,
          'region': [638, 533, 951, 670],
          'template': './img/阵容预设/御灵预设.bmp',
          'threshold': 0.8},
 '选择御灵一层': {'clickRegion': [95, 119, 191, 150],
            'disableGesture': True,
            'region': [910, 520, 1272, 714],
            'template': './img/副本/御灵/御灵挑战按钮.bmp',
            'threshold': 0.8},
 '选择御灵三层': {'clickRegion': [99, 363, 216, 394],
            'disableGesture': True,
            'region': [910, 520, 1272, 714],
            'template': './img/副本/御灵/御灵挑战按钮.bmp',
            'threshold': 0.8},
 '选择御灵二层': {'clickRegion': [93, 239, 189, 275],
            'disableGesture': True,
            'region': [910, 520, 1272, 714],
            'template': './img/副本/御灵/御灵挑战按钮.bmp',
            'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

from dataclasses import replace

from ....dungeon_choices import SPIRIT_BOSSES
from ...challenge_tabs import CHALLENGE_TAB_AREAS, selected_challenge_tab_params

SPIRIT_TABS = dict(zip(SPIRIT_BOSSES, CHALLENGE_TAB_AREAS, strict=True))
SPIRIT_CHALLENGE_BUTTONS = ('挑战按钮常用位置', '御灵挑战按钮')


# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class SpiritChallengeUI(SpiritChallengeUI):
    挑战按钮常用位置 = replace(SpiritChallengeUI.御灵挑战按钮, roi=(1035, 573, 128, 115))
    暗神龙已选 = JCustomRecognition(**selected_challenge_tab_params(0))
    暗白藏主已选 = JCustomRecognition(**selected_challenge_tab_params(1))
    暗黑豹已选 = JCustomRecognition(**selected_challenge_tab_params(2))
    暗孔雀已选 = JCustomRecognition(**selected_challenge_tab_params(3))
    二层选中底纹 = JCustomRecognition(
        roi=(185, 249, 20, 10), custom_recognition='LegacyMultiColor',
        custom_recognition_param={'first': '#862918', 'points': [(4, 0, '#862918'), (0, 3, '#862918'),
                                  (4, 3, '#862918')], 'tolerance': 18},
    )
    spirit_three_selected = JTemplateMatch(
        template=['live/spirit_three_selected.png'], roi=(90, 355, 125, 55), threshold=[0.95]
    )
    spirit_title = JTemplateMatch(
        template=['live/spirit_title.png'], roi=(145, 12, 85, 55), threshold=[0.9]
    )

setattr(SpiritChallengeUI, LEGACY['御灵', '御灵三层_已选择'], SpiritChallengeUI.spirit_three_selected)

LOCATORS = SpiritChallengeUI.locators()
