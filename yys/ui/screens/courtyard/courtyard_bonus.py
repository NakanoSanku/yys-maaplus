"""庭院加成面板。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import COURTYARD_BONUS_TAB

SCREEN_ID = 'courtyard_bonus'
SCREEN_NAME = '庭院加成面板'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ()

class CourtyardBonusUI(UI):
    退出庭院加成 = COURTYARD_BONUS_TAB

LOCATORS = CourtyardBonusUI.locators()

LEGACY = {('副本组队', '退出庭院加成'): '退出庭院加成'}
