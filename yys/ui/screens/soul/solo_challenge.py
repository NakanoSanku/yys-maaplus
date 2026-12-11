"""单人御魂觉醒挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    FIRST_SELECTED_CHALLENGE_TAB,
    FOURTH_SELECTED_CHALLENGE_TAB,
    SELECTED_CHALLENGE_FLOOR,
    THIRD_SELECTED_CHALLENGE_TAB,
)

SCREEN_ID = 'solo_challenge'
SCREEN_NAME = '单人御魂觉醒挑战页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ('tests/fixtures/live/solo_sea_sun/expected.json',)

class SoloChallengeUI(UI):
    挑战界面加成 = JCustomRecognition(roi=(13, 8, 1260, 153), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fadbc1', 'points': [[1, 0, '#fbdec4'], [24, 7, '#fdf2db'], [24, 20, '#f1dac1'], [27, 11, '#fcead2'], [6, 18, '#b6a493'], [13, 8, '#222222'], [20, 23, '#fbdec2'], [15, 3, '#3a3936'], [19, 9, '#fef9e2']], 'tolerance': 26})
    单人御魂觉醒 = JTemplateMatch(template=['准备和挑战/单人御魂觉醒.png'], roi=(898, 518, 376, 196), threshold=[0.8])
    大蛇阵容上锁 = JTemplateMatch(template=['准备和挑战/大蛇阵容上锁.png'], roi=(624, 635, 74, 73), threshold=[0.8])
    大蛇阵容解锁 = JTemplateMatch(template=['准备和挑战/大蛇阵容解锁.png'], roi=(624, 635, 74, 73), threshold=[0.8])
    单人副本解锁 = JTemplateMatch(template=['准备和挑战/单人副本解锁.png'], roi=(683, 641, 68, 70), threshold=[0.8])
    单人副本上锁 = JTemplateMatch(template=['准备和挑战/单人副本上锁.png'], roi=(683, 641, 68, 70), threshold=[0.8])
    觉醒御魂预设 = JTemplateMatch(template=['阵容预设/觉醒御魂预设.png'], roi=(583, 519, 359, 148), threshold=[0.8])

LOCATORS = SoloChallengeUI.locators()

LEGACY = {('加成管理', '挑战界面加成'): '挑战界面加成',
 ('单人挑战', '单人副本上锁'): '单人副本上锁',
 ('单人挑战', '单人副本解锁'): '单人副本解锁',
 ('单人挑战', '单人御魂觉醒'): '单人御魂觉醒',
 ('单人挑战', '大蛇阵容上锁'): '大蛇阵容上锁',
 ('单人挑战', '大蛇阵容解锁'): '大蛇阵容解锁',
 ('预设阵容', '觉醒御魂预设'): '觉醒御魂预设'}

# BEGIN SCREEN CUSTOMIZATIONS

from ...challenge_tabs import selected_challenge_row_params, selected_challenge_tab_params

class SoloChallengeUI(SoloChallengeUI):
    八岐大蛇已选 = FIRST_SELECTED_CHALLENGE_TAB
    日轮已选 = THIRD_SELECTED_CHALLENGE_TAB
    魂海已选 = FOURTH_SELECTED_CHALLENGE_TAB
    日轮副本标题 = JTemplateMatch(template=['live/solo_sun_title.png'], roi=(922, 87, 216, 86), threshold=[.87])
    魂海副本标题 = JTemplateMatch(template=['live/solo_sea_title.png'], roi=(920, 76, 227, 99), threshold=[.87])
    魂海日轮层数列表 = JOCR(roi=(130, 100, 62, 363), threshold=.36, expected=['^[壹贰叁肆]层$'])
    指定魂本单人挑战 = JTemplateMatch(template=['live/solo_sea_sun_challenge.png'],
                                       roi=(1126, 579, 141, 74), threshold=[.88])
    魂海日轮阵容上锁 = JTemplateMatch(template=['live/solo_sea_sun_formation_locked.png'],
                                       roi=(688, 650, 57, 43), threshold=[.94])
    魂海日轮阵容解锁 = JTemplateMatch(template=['live/solo_sea_sun_formation_unlocked.png'],
                                       roi=(688, 650, 57, 43), threshold=[.94])
    御魂层数列表 = JOCR(roi=(127, 90, 78, 600), threshold=0.3,
                       expected=['^(?:[壹贰叁肆伍陆柒捌玖拾]层|悲鸣|神罚|虚无)$'])
    选中层数色带 = SELECTED_CHALLENGE_FLOOR

LOCATORS = SoloChallengeUI.locators()
LEGACY[('单人挑战', '指定魂本单人挑战')] = '指定魂本单人挑战'
LEGACY[('单人挑战', '魂海日轮阵容上锁')] = '魂海日轮阵容上锁'
LEGACY[('单人挑战', '魂海日轮阵容解锁')] = '魂海日轮阵容解锁'
