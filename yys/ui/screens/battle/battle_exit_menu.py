"""战斗退出菜单。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import UPPER_RIGHT_RED_CLOSE

SCREEN_ID = 'battle_exit_menu'
SCREEN_NAME = '战斗退出菜单'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()

class BattleExitMenuUI(UI):
    大红叉 = UPPER_RIGHT_RED_CLOSE
    退出 = JTemplateMatch(template=['公用/退出.png'], roi=(802, 16, 464, 264), threshold=[0.8])

LOCATORS = BattleExitMenuUI.locators()

LEGACY = {('返回', '大红叉'): '大红叉', ('退出突破界面', '退出'): '退出'}
