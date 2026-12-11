"""月之海·宁息商店购买确认。"""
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
