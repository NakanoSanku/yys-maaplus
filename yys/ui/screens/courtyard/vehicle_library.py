"""胧车探索的载具库标题。"""

from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'vehicle_library'
SCREEN_NAME = '载具库'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/vehicle_library/expected.json',)

class VehicleLibraryUI(UI):
    标题 = JTemplateMatch(template=['live/vehicle_library_title.png'], roi=(145, 12, 115, 50), threshold=[0.92])

LOCATORS = VehicleLibraryUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
