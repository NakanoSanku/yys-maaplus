"""业原火失败页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import SOUL_AND_SPIRIT_FAILURE_BANNER, SOUL_AND_SPIRIT_FAILURE_SCREEN

SCREEN_ID = 'sougenbi_failure'
SCREEN_NAME = '业原火失败页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ()

class SougenbiFailureUI(UI):
    imageTemplates_业原火失败 = SOUL_AND_SPIRIT_FAILURE_SCREEN
    settlements_业原火失败结算 = SOUL_AND_SPIRIT_FAILURE_BANNER

LOCATORS = SougenbiFailureUI.locators()

LEGACY = {('结算', 'imageTemplates/业原火失败'): 'imageTemplates_业原火失败', ('结算', 'settlements/业原火失败结算'): 'settlements_业原火失败结算'}

SETTLEMENTS = {'settlements_业原火失败结算': {'areas': [(921, 355, 340, 190)], 'method': 1}}
