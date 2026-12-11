"""邮箱全部领取确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import RIGHT_CONFIRM_BUTTON

SCREEN_ID = 'mail_claim_confirm'
SCREEN_NAME = '邮箱全部领取确认弹窗'
SCENARIO = 'mail'
SCENARIO_NAME = '邮箱'
FIXTURES = ()

class MailClaimConfirmUI(UI):
    全部领取确定 = RIGHT_CONFIRM_BUTTON

LOCATORS = MailClaimConfirmUI.locators()

LEGACY = {('领取邮箱', '全部领取确定'): '全部领取确定'}
