"""孔雀国·唤息商店确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_summon'
SCREEN_NAME = '孔雀国·唤息商店确认弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueSummonUI(UI):
    是否召唤商店 = JTemplateMatch(template=['六道觉/是否召唤商店.png'], roi=(660, 291, 85, 50), threshold=[0.8])
    确认按钮 = JTemplateMatch(template=['公用/通用确认按钮.png'], roi=(391, 378, 489, 125), threshold=[0.8])

LOCATORS = JueSummonUI.locators()

LEGACY = {('六道觉', '是否召唤商店'): '是否召唤商店', ('六道觉', '确认按钮'): '确认按钮'}

CLICK_AREAS = {}

METADATA = {'是否召唤商店': {'region': [660, 291, 745, 341], 'template': './img/六道觉/是否召唤商店.bmp', 'threshold': 0.8},
 '确认按钮': {'region': [391, 378, 880, 503], 'template': './img/公用/通用确认按钮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
