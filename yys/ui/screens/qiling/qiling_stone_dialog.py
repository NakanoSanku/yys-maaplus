"""购买鸣契石弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_stone_dialog'
SCREEN_NAME = '购买鸣契石弹窗'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ()

class QilingStoneDialogUI(UI):
    购买鸣契石 = JTemplateMatch(template=['副本/契灵/购买鸣契石.png'], roi=(571, 102, 130, 85), threshold=[0.9])

LOCATORS = QilingStoneDialogUI.locators()

LEGACY = {('契灵', '购买鸣契石'): '购买鸣契石'}
