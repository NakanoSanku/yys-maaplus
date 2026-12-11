"""式神召唤页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'summon'
SCREEN_NAME = '式神召唤页'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()

class SummonUI(UI):
    普通召唤 = JTemplateMatch(template=['公用/普通召唤.png'], roi=(373, 561, 179, 154), threshold=[0.7])

LOCATORS = SummonUI.locators()

LEGACY = {('抽厕纸', '普通召唤'): '普通召唤'}
