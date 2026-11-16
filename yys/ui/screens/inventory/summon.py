"""式神召唤页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'summon'
SCREEN_NAME = '式神召唤页'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class SummonUI(UI):
    普通召唤 = JTemplateMatch(template=['公用/普通召唤.png'], roi=(373, 561, 179, 154), threshold=[0.7])

LOCATORS = SummonUI.locators()

LEGACY = {('抽厕纸', '普通召唤'): '普通召唤'}

CLICK_AREAS = {}

METADATA = {'普通召唤': {'region': [373, 561, 552, 715], 'template': './img/公用/普通召唤.bmp', 'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
