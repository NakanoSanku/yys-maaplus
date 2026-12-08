"""业原火结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'sougenbi_result'
SCREEN_NAME = '业原火结算页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ('tests/fixtures/live/sougenbi_settlement/expected.json',)

class SougenbiResultUI(UI):
    imageTemplates_业原火结算 = JTemplateMatch(template=['副本/业原火/业原火结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_业原火胜利结算 = JTemplateMatch(template=['副本/业原火/业原火结算.png'], roi=(23, 19, 151, 682), threshold=[0.8])

LOCATORS = SougenbiResultUI.locators()

LEGACY = {('结算', 'imageTemplates/业原火结算'): 'imageTemplates_业原火结算', ('结算', 'settlements/业原火胜利结算'): 'settlements_业原火胜利结算'}

SETTLEMENTS = {'settlements_业原火胜利结算': {'areas': [(921, 355, 340, 190)], 'method': 1}}
