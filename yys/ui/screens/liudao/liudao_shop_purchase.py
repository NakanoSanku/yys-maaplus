"""月之海·宁息商店购买确认。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_shop_purchase'
SCREEN_NAME = '月之海·宁息商店购买确认'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoShopPurchaseUI(UI):
    是否购买 = JTemplateMatch(template=['六道椒图/是否购买.png'], roi=(495, 278, 279, 84), threshold=[0.8])

LOCATORS = LiudaoShopPurchaseUI.locators()

LEGACY = {('六道椒图', '是否购买'): '是否购买'}

CLICK_AREAS = {}

METADATA = {'是否购买': {'region': [495, 278, 774, 362], 'template': './img/六道椒图/是否购买.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
