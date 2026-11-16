"""结算失败提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'结算失败': {'region': [671, 276, 842, 352], 'template': './img/游戏弹窗处理/结算失败.bmp', 'threshold': 0.8},
 '结算失败确认': {'region': [550, 374, 728, 465], 'template': './img/游戏弹窗处理/结算失败确认.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
