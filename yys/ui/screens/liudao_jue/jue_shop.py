"""孔雀国·宁息之屿商店。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_shop'
SCREEN_NAME = '孔雀国·宁息之屿商店'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueShopUI(UI):
    购买六道轰雷 = JCustomRecognition(roi=(700, 84, 484, 627), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['六道觉/购买六道轰雷.png'], 'thresholds': [0.7], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    商店刷新 = JTemplateMatch(template=['六道觉/商店刷新.png'], roi=(528, 566, 181, 145), threshold=[0.8])
    商店离开 = JTemplateMatch(template=['六道觉/商店离开.png'], roi=(1168, 576, 101, 126), threshold=[0.8])

LOCATORS = JueShopUI.locators()

LEGACY = {('六道觉', '商店刷新'): '商店刷新', ('六道觉', '商店离开'): '商店离开', ('六道觉', '购买六道轰雷'): '购买六道轰雷'}

CLICK_AREAS = {}

METADATA = {'商店刷新': {'region': [528, 566, 709, 711], 'template': './img/六道觉/商店刷新.bmp', 'threshold': 0.8},
 '商店离开': {'region': [1168, 576, 1269, 702], 'template': './img/六道觉/商店离开.bmp', 'threshold': 0.8},
 '购买六道轰雷': {'isColor': True,
            'region': [700, 84, 1184, 711],
            'template': './img/六道觉/购买六道轰雷.bmp',
            'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class JueShopUI(JueShopUI):
    balance = JOCR(roi=(0, 0, 1280, 720), expected=['(?:当前金币|金币)\\s*[:：]'], threshold=0.85)

LOCATORS = JueShopUI.locators()
