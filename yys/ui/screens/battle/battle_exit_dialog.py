"""退出战斗确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'battle_exit_dialog'
SCREEN_NAME = '退出战斗确认弹窗'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()

class BattleExitDialogUI(UI):
    退出确认 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(415, 226, 461, 304), threshold=[0.8])

LOCATORS = BattleExitDialogUI.locators()

LEGACY = {('返回', '退出确认'): '退出确认'}
