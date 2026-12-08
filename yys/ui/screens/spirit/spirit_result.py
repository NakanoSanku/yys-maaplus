"""御灵胜利结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'spirit_result'
SCREEN_NAME = '御灵胜利结算页'
SCENARIO = 'spirit'
SCENARIO_NAME = '御灵'
FIXTURES = ('tests/fixtures/live/spirit_result_御灵胜利结算/expected.json',)

class SpiritResultUI(UI):
    御灵结算 = JTemplateMatch(template=['副本/御灵/御灵结算.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    imageTemplates_御灵结算 = JTemplateMatch(template=['副本/御灵/御灵结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_御灵胜利结算 = JTemplateMatch(template=['副本/御灵/御灵结算.png'], roi=(67, 537, 204, 93), threshold=[0.8])

LOCATORS = SpiritResultUI.locators()

LEGACY = {('御灵', '御灵结算'): '御灵结算',
 ('结算', 'imageTemplates/御灵结算'): 'imageTemplates_御灵结算',
 ('结算', 'settlements/御灵胜利结算'): 'settlements_御灵胜利结算'}

CLICK_AREAS = {'御灵结算': (952, 301, 306, 249)}

SETTLEMENTS = {'settlements_御灵胜利结算': {'areas': [(952, 301, 306, 249)], 'method': 1}}

DATA = {('御灵', '结算点击区域'): [952, 301, 1258, 550]}
