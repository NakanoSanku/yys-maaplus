"""召唤结果页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'summon_result'
SCREEN_NAME = '召唤结果页'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()

class SummonResultUI(UI):
    再次召唤 = JTemplateMatch(template=['公用/再次召唤.png'], roi=(636, 583, 268, 125), threshold=[0.8])
    确定 = JTemplateMatch(template=['公用/组队确定.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    跳过获得式神 = JTemplateMatch(template=['活动/活动二/跳过获得式神.png'], roi=(839, 102, 136, 96), threshold=[0.8])

LOCATORS = SummonResultUI.locators()

LEGACY = {('抽厕纸', '再次召唤'): '再次召唤', ('抽厕纸', '确定'): '确定', ('活动二', '跳过获得式神'): '跳过获得式神'}
