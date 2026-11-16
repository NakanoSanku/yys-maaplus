"""退出战斗确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'退出确认': {'region': [415, 226, 876, 530], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
