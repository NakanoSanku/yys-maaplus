"""战斗退出菜单。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'battle_exit_menu'
SCREEN_NAME = '战斗退出菜单'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BattleExitMenuUI(UI):
    大红叉 = JTemplateMatch(template=['奉纳御魂/大红叉.png'], roi=(1135, 75, 130, 115), threshold=[0.6])
    退出 = JTemplateMatch(template=['公用/退出.png'], roi=(802, 16, 464, 264), threshold=[0.8])

LOCATORS = BattleExitMenuUI.locators()

LEGACY = {('返回', '大红叉'): '大红叉', ('退出突破界面', '退出'): '退出'}

CLICK_AREAS = {}

METADATA = {'大红叉': {'region': [1135, 75, 1265, 190], 'template': './img/奉纳御魂/大红叉.bmp', 'threshold': 0.6},
 '退出': {'region': [802, 16, 1266, 280], 'template': './img/公用/退出.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
