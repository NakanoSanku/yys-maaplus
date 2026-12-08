"""月之海·宁息之屿商店。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_shop'
SCREEN_NAME = '月之海·宁息之屿商店'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoShopUI(UI):
    商店柔风 = JCustomRecognition(roi=(662, 91, 483, 585), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['六道椒图/商店柔风.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    宁息之屿 = JTemplateMatch(template=['六道椒图/宁息之屿.png'], roi=(79, 13, 161, 56), threshold=[0.8])

LOCATORS = LiudaoShopUI.locators()

LEGACY = {('六道椒图', '商店柔风'): '商店柔风', ('六道椒图', '宁息之屿'): '宁息之屿'}
