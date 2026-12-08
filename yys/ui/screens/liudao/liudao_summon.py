"""月之海·唤息召唤确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_summon'
SCREEN_NAME = '月之海·唤息召唤确认弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoSummonUI(UI):
    召唤 = JTemplateMatch(template=['六道椒图/召唤.png'], roi=(620, 274, 147, 78), threshold=[0.7])

LOCATORS = LiudaoSummonUI.locators()

LEGACY = {('六道椒图', '召唤'): '召唤'}
