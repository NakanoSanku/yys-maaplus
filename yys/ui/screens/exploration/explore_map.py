"""探索章节地图。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'explore_map'
SCREEN_NAME = '探索章节地图'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ('tests/fixtures/live/exploration_map/expected.json',)

class ExploreMapUI(UI):
    局内宝箱 = JCustomRecognition(roi=(6, 504, 470, 127), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e36450', 'points': [[19, 17, '#9e2216'], [20, 12, '#b23419'], [25, 0, '#d08a39'], [24, 25, '#c98b12'], [29, 3, '#4f0707'], [18, 11, '#b23519'], [9, 17, '#f4d855'], [11, 0, '#e75517'], [13, 23, '#951c16']], 'tolerance': 15})
    式神录 = JTemplateMatch(template=['公用/式神录.png'], roi=(744, 600, 136, 112), threshold=[0.8])
    小怪 = JTemplateMatch(template=['探索/小怪.png'], roi=(1, 188, 1270, 438), threshold=[0.8])
    大怪 = JTemplateMatch(template=['探索/大怪.png'], roi=(1, 188, 1270, 438), threshold=[0.8])
    阵容未上锁 = JTemplateMatch(template=['探索/阵容未上锁.png'], roi=(869, 630, 78, 69), threshold=[0.8])
    探索阵容上锁 = JTemplateMatch(template=['探索/探索阵容上锁.png'], roi=(869, 630, 78, 69), threshold=[0.8])
    探索界面 = JTemplateMatch(template=['探索/探索界面.png'], roi=(975, 586, 214, 46), threshold=[0.8])

LOCATORS = ExploreMapUI.locators()

LEGACY = {('探索', '大怪'): '大怪',
 ('探索', '小怪'): '小怪',
 ('探索', '局内宝箱'): '局内宝箱',
 ('探索', '式神录'): '式神录',
 ('探索', '探索界面'): '探索界面',
 ('探索', '探索阵容上锁'): '探索阵容上锁',
 ('探索', '阵容未上锁'): '阵容未上锁'}

# BEGIN SCREEN CUSTOMIZATIONS

class ExploreMapUI(ExploreMapUI):
    队伍预设 = JTemplateMatch(
        template=['阵容预设/个突寮突预设.png'], roi=(690, 625, 78, 71), threshold=[0.90]
    )

LOCATORS = ExploreMapUI.locators()
