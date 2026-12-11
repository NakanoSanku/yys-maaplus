"""结算失败提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'settlement_error_dialog'
SCREEN_NAME = '结算失败提示'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()

class SettlementErrorDialogUI(UI):
    结算失败 = JTemplateMatch(template=['游戏弹窗处理/结算失败.png'], roi=(671, 276, 171, 76), threshold=[0.8])
    结算失败确认 = JTemplateMatch(template=['游戏弹窗处理/结算失败确认.png'], roi=(550, 374, 178, 91), threshold=[0.8])

LOCATORS = SettlementErrorDialogUI.locators()

LEGACY = {('监听游戏异常', '结算失败'): '结算失败', ('监听游戏异常', '结算失败确认'): '结算失败确认'}
