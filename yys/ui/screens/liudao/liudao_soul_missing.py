"""月之海·御魂配置不全提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_soul_missing'
SCREEN_NAME = '月之海·御魂配置不全提示'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoSoulMissingUI(UI):
    御魂不全 = JTemplateMatch(template=['六道椒图/御魂不全.png'], roi=(702, 277, 127, 42), threshold=[0.8])

LOCATORS = LiudaoSoulMissingUI.locators()

LEGACY = {('六道椒图', '御魂不全'): '御魂不全'}

CLICK_AREAS = {}

METADATA = {'御魂不全': {'region': [702, 277, 829, 319], 'template': './img/六道椒图/御魂不全.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
