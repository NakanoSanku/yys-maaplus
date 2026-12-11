"""个人突破刷新确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import CENTER_CONFIRM_BUTTON

SCREEN_ID = 'personal_refresh_dialog'
SCREEN_NAME = '个人突破刷新确认弹窗'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()

class PersonalRefreshDialogUI(UI):
    刷新确认 = CENTER_CONFIRM_BUTTON

LOCATORS = PersonalRefreshDialogUI.locators()

LEGACY = {('个人突破', '刷新确认'): '刷新确认'}
