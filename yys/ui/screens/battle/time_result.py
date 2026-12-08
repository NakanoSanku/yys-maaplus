"""通关时间结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'time_result'
SCREEN_NAME = '通关时间结算页'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()

class TimeResultUI(UI):
    imageTemplates_通关时间结算 = JTemplateMatch(template=['结算/通关时间结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_通关时间结算 = JTemplateMatch(template=['结算/通关时间结算.png'], roi=(53, 450, 413, 211), threshold=[0.8])

LOCATORS = TimeResultUI.locators()

LEGACY = {('结算', 'imageTemplates/通关时间结算'): 'imageTemplates_通关时间结算', ('结算', 'settlements/通关时间结算'): 'settlements_通关时间结算'}

SETTLEMENTS = {'settlements_通关时间结算': {'areas': [(918, 326, 186, 220), (1187, 402, 80, 145)], 'method': 1}}
