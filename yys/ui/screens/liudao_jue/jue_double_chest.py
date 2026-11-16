"""孔雀国·双倍宝箱弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_double_chest'
SCREEN_NAME = '孔雀国·双倍宝箱弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueDoubleChestUI(UI):
    双倍宝箱取消 = JTemplateMatch(template=['六道觉/双倍宝箱.png'], roi=(566, 317, 169, 93), threshold=[0.8])
    双倍宝箱使用 = JTemplateMatch(template=['六道觉/双倍宝箱.png'], roi=(566, 317, 169, 93), threshold=[0.8])

LOCATORS = JueDoubleChestUI.locators()

LEGACY = {('六道觉', '双倍宝箱使用'): '双倍宝箱使用', ('六道觉', '双倍宝箱取消'): '双倍宝箱取消'}

CLICK_AREAS = {'双倍宝箱使用': (670, 423, 117, 44), '双倍宝箱取消': (474, 421, 115, 49)}

METADATA = {'双倍宝箱使用': {'clickRegion': [670, 423, 787, 467],
            'region': [566, 317, 735, 410],
            'template': './img/六道觉/双倍宝箱.png',
            'threshold': 0.8},
 '双倍宝箱取消': {'clickRegion': [474, 421, 589, 470],
            'region': [566, 317, 735, 410],
            'template': './img/六道觉/双倍宝箱.png',
            'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
