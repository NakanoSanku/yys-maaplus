"""通关时间结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'imageTemplates_通关时间结算': {'template': './img/结算/通关时间结算.bmp'},
 'settlements_通关时间结算': {'region': [53, 450, 466, 661], 'template': './img/结算/通关时间结算.bmp', 'threshold': 0.8}}

SETTLEMENTS = {'settlements_通关时间结算': {'areas': [(918, 326, 186, 220), (1187, 402, 80, 145)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
