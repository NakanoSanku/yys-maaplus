"""胧车探索的呱太工坊标题。"""

from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'vehicle_workshop'
SCREEN_NAME = '呱太工坊'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/vehicle_workshop/expected.json',)

class VehicleWorkshopUI(UI):
    标题 = JTemplateMatch(template=['live/vehicle_workshop_title.png'], roi=(80, 12, 151, 50), threshold=[0.92])

LOCATORS = VehicleWorkshopUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
