"""月之海·御魂配置不全提示。"""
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
