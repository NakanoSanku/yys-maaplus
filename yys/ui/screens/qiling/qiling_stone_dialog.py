"""购买鸣契石弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'购买鸣契石': {'region': [571, 102, 701, 187], 'template': './img/副本/契灵/购买鸣契石.bmp', 'threshold': 0.9}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
