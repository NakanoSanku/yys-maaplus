"""体力不足提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'无体力': {'region': [486, 309, 812, 425], 'template': './img/游戏弹窗处理/无体力.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
