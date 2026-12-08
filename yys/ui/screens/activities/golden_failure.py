"""藏金台阁失败页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'golden_failure'
SCREEN_NAME = '藏金台阁失败页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class GoldenFailureUI(UI):
    imageTemplates_藏金台阁失败 = JTemplateMatch(template=['结算/藏金台阁失败.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_藏金台阁失败 = JTemplateMatch(template=['结算/藏金台阁失败.png'], roi=(399, 169, 72, 59), threshold=[0.8])

LOCATORS = GoldenFailureUI.locators()

LEGACY = {('结算', 'imageTemplates/藏金台阁失败'): 'imageTemplates_藏金台阁失败', ('结算', 'settlements/藏金台阁失败'): 'settlements_藏金台阁失败'}

SETTLEMENTS = {'settlements_藏金台阁失败': {'areas': [(1147, 465, 122, 140), (794, 636, 385, 75)], 'method': 1}}
