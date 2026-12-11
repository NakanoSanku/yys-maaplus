"""退出战斗确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import CENTER_CONFIRM_BUTTON

SCREEN_ID = 'battle_exit_dialog'
SCREEN_NAME = '退出战斗确认弹窗'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()

class BattleExitDialogUI(UI):
    退出确认 = CENTER_CONFIRM_BUTTON

LOCATORS = BattleExitDialogUI.locators()

LEGACY = {('返回', '退出确认'): '退出确认'}
