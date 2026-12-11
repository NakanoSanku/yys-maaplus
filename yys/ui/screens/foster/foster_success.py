"""寄养成功提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_success'
SCREEN_NAME = '寄养成功提示'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()

class FosterSuccessUI(UI):
    寄养成功_友 = JTemplateMatch(template=['阴阳寮/寄养/寄养成功_友.png'], roi=(954, 39, 317, 128), threshold=[0.8])

LOCATORS = FosterSuccessUI.locators()

LEGACY = {('寄养', '寄养成功_友'): '寄养成功_友'}
