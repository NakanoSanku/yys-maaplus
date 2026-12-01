"""斗技匹配成功动画中的确认文字。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'duel_matching'
SCREEN_NAME = '斗技匹配确认'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()


class DuelMatchingUI(UI):
    匹配成功 = JTemplateMatch(template=['live/duel_matched.png'], roi=(531, 513, 218, 94), threshold=[0.87])


LOCATORS = DuelMatchingUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
