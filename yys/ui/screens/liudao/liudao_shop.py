"""月之海·宁息之屿商店。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'商店柔风': {'isColor': True,
          'region': [662, 91, 1145, 676],
          'template': './img/六道椒图/商店柔风.bmp',
          'threshold': 0.8},
 '宁息之屿': {'region': [79, 13, 240, 69], 'template': './img/六道椒图/宁息之屿.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
