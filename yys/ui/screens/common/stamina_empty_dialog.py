"""体力不足提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'stamina_empty_dialog'
SCREEN_NAME = '体力不足提示'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()

class StaminaEmptyDialogUI(UI):
    无体力 = JTemplateMatch(template=['游戏弹窗处理/无体力.png'], roi=(486, 309, 326, 116), threshold=[0.8])

LOCATORS = StaminaEmptyDialogUI.locators()

LEGACY = {('监听游戏异常', '无体力'): '无体力'}
