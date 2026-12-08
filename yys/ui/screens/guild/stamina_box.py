"""体力食盒弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'stamina_box'
SCREEN_NAME = '体力食盒弹窗'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()

class StaminaBoxUI(UI):
    体力盒领取 = JTemplateMatch(template=['阴阳寮/寄养/取出.png'], roi=(515, 466, 270, 138), threshold=[0.8])

LOCATORS = StaminaBoxUI.locators()

LEGACY = {('寄养', '体力盒领取'): '体力盒领取'}
