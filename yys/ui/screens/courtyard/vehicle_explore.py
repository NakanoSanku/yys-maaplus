"""胧车探索首页标题。"""

from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'vehicle_explore'
SCREEN_NAME = '胧车探索'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/vehicle_explore/expected.json',)

class VehicleExploreUI(UI):
    标题 = JTemplateMatch(template=['live/vehicle_explore_title.png'], roi=(145, 12, 145, 50), threshold=[0.92])

LOCATORS = VehicleExploreUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
