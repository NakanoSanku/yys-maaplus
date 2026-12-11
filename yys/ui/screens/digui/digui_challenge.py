"""地域鬼王挑战详情页。"""
from dataclasses import asdict

from maa.pipeline import JOCR, JAnd, JCustomRecognition, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'digui_challenge'
SCREEN_NAME = '地域鬼王挑战详情页'
SCENARIO = 'digui'
SCENARIO_NAME = '地域鬼王'
FIXTURES = ()

class DiguiChallengeUI(UI):
    地鬼挑战按钮 = JTemplateMatch(template=['副本/地域鬼王/地鬼挑战按钮.png'], roi=(1030, 450, 245, 200), threshold=[0.8])
    滑块 = JTemplateMatch(template=['副本/地域鬼王/滑块.png'], roi=(131, 154, 459, 174), threshold=[0.8])
    一级 = JTemplateMatch(template=['副本/地域鬼王/一级.png'], roi=(131, 154, 459, 174), threshold=[0.8])
    普 = JTemplateMatch(template=['副本/地域鬼王/普.png'], roi=(241, 100, 126, 73), threshold=[0.8])
    极 = JTemplateMatch(template=['副本/地域鬼王/极.png'], roi=(241, 100, 126, 73), threshold=[0.8])
    地鬼红叉 = JCustomRecognition(roi=(1148, 10, 114, 79), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/地域鬼王/地鬼红叉.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 5, 'ratio': 0.4})
    地鬼上锁 = JTemplateMatch(template=['副本/地域鬼王/地鬼上锁.png'], roi=(1067, 626, 140, 78), threshold=[0.8])
    地鬼解锁 = JTemplateMatch(template=['副本/地域鬼王/地鬼解锁.png'], roi=(1067, 626, 140, 78), threshold=[0.8])
    地鬼预设 = JTemplateMatch(template=['阵容预设/地鬼预设.png'], roi=(1137, 212, 128, 164), threshold=[0.8])

LOCATORS = DiguiChallengeUI.locators()

LEGACY = {('地域鬼王', '一级'): '一级',
 ('地域鬼王', '地鬼上锁'): '地鬼上锁',
 ('地域鬼王', '地鬼挑战按钮'): '地鬼挑战按钮',
 ('地域鬼王', '地鬼红叉'): '地鬼红叉',
 ('地域鬼王', '地鬼解锁'): '地鬼解锁',
 ('地域鬼王', '普'): '普',
 ('地域鬼王', '极'): '极',
 ('地域鬼王', '滑块'): '滑块',
 ('预设阵容', '地鬼预设'): '地鬼预设'}

DATA = {('地域鬼王', '挑战按钮点击区域'): [1104, 505, 1207, 583], ('地域鬼王', '难度一级滑动目标'): [47, 234, 120, 344]}

# BEGIN SCREEN CUSTOMIZATIONS
FIXTURES = ('tests/fixtures/live/digui_preset/expected.json', 'tests/fixtures/live/digui_level/expected.json')

class DiguiChallengeUI(DiguiChallengeUI):
    挑战词条 = JOCR(roi=(80, 245, 640, 312), expected=['^.*(?:条件|怪物|敌方|反伤|反弹|魅妖|免疫|速度|减伤|御魂|无法).+$'], threshold=0.79)
    收藏 = JOCR(roi=(60, 38, 1135, 600), expected=['^(?:收藏|添加收藏)$'], threshold=0.85)
    已收藏 = JOCR(roi=(60, 38, 1135, 600), expected=['^(?:已收藏|取消收藏)$'], threshold=0.85)
    地点标题 = JAnd(all_of=[
        {'recognition': {'type': 'TemplateMatch', 'param': asdict(DiguiChallengeUI.地鬼挑战按钮)}},
        {'recognition': {'type': 'OCR', 'param': asdict(JOCR(
            roi=(113, 32, 450, 74), expected=[r'^[\u3400-\u9fff·]{2,18}[!！]?$'],
            threshold=.45, only_rec=True))}},
    ], box_index=1)
    难度等级 = JOCR(roi=(319, 188, 54, 44), expected=[r'^[0-9]{1,2}$'], threshold=0.3, only_rec=True)
    难度加号 = JTemplateMatch(template=['副本/地域鬼王/难度加号.png'], roi=(412, 167, 80, 76), threshold=[0.9])
    难度减号 = JTemplateMatch(template=['副本/地域鬼王/难度减号.png'], roi=(203, 167, 80, 76), threshold=[0.9])

LOCATORS.update(DiguiChallengeUI.locators())
