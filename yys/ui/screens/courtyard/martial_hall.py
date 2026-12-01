"""町中武馆的斗技入口与返回控件。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'martial_hall'
SCREEN_NAME = '町中武馆'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ()


class MartialHallUI(UI):
    武馆返回 = JTemplateMatch(template=['live/town_back.png'], roi=(13, 10, 104, 105), threshold=[0.87])
    斗技招牌 = JTemplateMatch(template=['live/martial_hall_duel_sign.png'], roi=(700, 221, 78, 112), threshold=[0.89])


LOCATORS = MartialHallUI.locators()
CLICK_AREAS = {'斗技招牌': (620, 299, 74, 80)}
LEGACY = METADATA = SETTLEMENTS = DATA = {}
