"""单人御魂觉醒挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'solo_challenge'
SCREEN_NAME = '单人御魂觉醒挑战页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ()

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
    八岐大蛇已选 = JCustomRecognition(**selected_challenge_tab_params(0))
    御魂层数列表 = JOCR(roi=(127, 90, 78, 600), threshold=0.3,
                       expected=['^(?:[壹贰叁肆伍陆柒捌玖拾]层|悲鸣|神罚|虚无)$'])
    选中层数色带 = JCustomRecognition(**selected_challenge_row_params())

LOCATORS = SoloChallengeUI.locators()
