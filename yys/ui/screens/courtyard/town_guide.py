"""关闭町中模式设置后，游戏说明如何重新打开设置。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'town_guide'
SCREEN_NAME = '町中设置提示'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/hyakki/expected.json',)


class TownGuideUI(UI):
    町中设置路径 = JTemplateMatch(template=['live/town_mode_guide.png'], roi=(504, 300, 308, 79), threshold=[0.92])
    町中提示继续 = JTemplateMatch(template=['live/town_mode_guide_continue.png'], roi=(515, 438, 242, 79), threshold=[0.88])


LOCATORS = TownGuideUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
