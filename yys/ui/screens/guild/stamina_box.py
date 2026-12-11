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

# BEGIN SCREEN CUSTOMIZATIONS

class StaminaBoxUI(StaminaBoxUI):
    食盒标题 = JOCR(roi=(360, 36, 560, 192), expected=['^体力食盒$'], threshold=0.79)
    酒壶标题 = JOCR(roi=(360, 36, 560, 192), expected=['^经验酒壶$'], threshold=0.79)
    酒壶领取 = JOCR(roi=(460, 416, 385, 215), expected=['^取出$', '^领取$'], threshold=0.85)
    关闭 = JTemplateMatch(template=['live/own_barrier_invite_close.png'], roi=(810, 26, 365, 238), threshold=[0.9])

LOCATORS = StaminaBoxUI.locators()
