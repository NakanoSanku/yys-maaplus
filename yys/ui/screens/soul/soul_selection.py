"""御魂副本选择页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'soul_selection'
SCREEN_NAME = '御魂副本选择页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ('tests/fixtures/live/soul_selection/expected.json',)

class SoulSelectionUI(UI):
    御魂选择界面 = JTemplateMatch(template=['副本/业原火/御魂选择界面.png'], roi=(1151, 604, 114, 110), threshold=[0.8])

LOCATORS = SoulSelectionUI.locators()

LEGACY = {('业原火', '御魂选择界面'): '御魂选择界面'}

CLICK_AREAS = {'御魂选择界面': (426, 133, 175, 247)}

# BEGIN SCREEN CUSTOMIZATIONS

OROCHI_CARD_AREA = (160, 192, 108, 115)

class SoulSelectionUI(SoulSelectionUI):
    虚无大蛇开启 = JOCR(roi=(310, 420, 680, 176), expected=['^虚无大蛇开启$'], threshold=0.9, only_rec=True)
    御魂页标题 = JTemplateMatch(template=['副本/业原火/御魂页标题.png'], roi=(144, 10, 87, 54), threshold=[0.91])
    业原火页签 = JOCR(roi=(25, 260, 42, 115), expected=['^业原火$'], threshold=0.9)
    日轮卡片 = JTemplateMatch(template=['live/solo_sun_card.png'], roi=(874, 119, 76, 217), threshold=[.87])
    魂海卡片 = JTemplateMatch(template=['live/solo_sea_card.png'], roi=(1151, 92, 103, 246), threshold=[.87])

LOCATORS = SoulSelectionUI.locators()
