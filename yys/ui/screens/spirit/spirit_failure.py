"""御灵失败结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import SOUL_AND_SPIRIT_FAILURE_BANNER, SOUL_AND_SPIRIT_FAILURE_SCREEN

SCREEN_ID = 'spirit_failure'
SCREEN_NAME = '御灵失败结算页'
SCENARIO = 'spirit'
SCENARIO_NAME = '御灵'
FIXTURES = ()

class SpiritFailureUI(UI):
    御灵失败 = JTemplateMatch(template=['副本/业原火/业原火失败.png'], roi=(311, 428, 202, 181), threshold=[0.8])
    imageTemplates_御灵失败 = SOUL_AND_SPIRIT_FAILURE_SCREEN
    settlements_御灵失败结算 = SOUL_AND_SPIRIT_FAILURE_BANNER

LOCATORS = SpiritFailureUI.locators()

LEGACY = {('御灵', '御灵失败'): '御灵失败',
 ('结算', 'imageTemplates/御灵失败'): 'imageTemplates_御灵失败',
 ('结算', 'settlements/御灵失败结算'): 'settlements_御灵失败结算'}

CLICK_AREAS = {'御灵失败': (952, 301, 306, 249)}

SETTLEMENTS = {'settlements_御灵失败结算': {'areas': [(952, 301, 306, 249)], 'method': 1}}
