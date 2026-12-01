"""町中场景中的活动招牌和返回庭院按钮。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'town'
SCREEN_NAME = '町中'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/hyakki/expected.json',)


class TownUI(UI):
    百鬼夜行招牌 = JTemplateMatch(template=['live/town_hyakki_sign.png'], roi=(596, 240, 165, 200), threshold=[0.88])
    町中返回 = JTemplateMatch(template=['live/town_back.png'], roi=(13, 21, 104, 101), threshold=[0.87])
    町中武馆招牌 = JTemplateMatch(template=['live/town_martial_hall_sign.png'], roi=(279, 300, 108, 205), threshold=[0.88])


LOCATORS = TownUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
