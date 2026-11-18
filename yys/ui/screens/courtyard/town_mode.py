"""首次进入町中时出现的模式设置。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'town_mode'
SCREEN_NAME = '町中模式设置'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/hyakki/expected.json',)


class TownModeUI(UI):
    町中模式标题 = JTemplateMatch(template=['live/town_mode_title.png'], roi=(512, 43, 252, 71), threshold=[0.9])
    町中模式关闭 = JTemplateMatch(template=['live/town_mode_close.png'], roi=(1098, 34, 92, 80), threshold=[0.84])


LOCATORS = TownModeUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
