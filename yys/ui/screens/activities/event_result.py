"""活动结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'event_result'
SCREEN_NAME = '活动结算页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class EventResultUI(UI):
    settlements_活动结算 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(328, 299, 639, 404), threshold=[0.8])

LOCATORS = EventResultUI.locators()

LEGACY = {('结算', 'settlements/活动结算'): 'settlements_活动结算'}

SETTLEMENTS = {'settlements_活动结算': {'areas': [(405, 612, 391, 94)], 'method': 1}}
