"""茸茨跃动胜利页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'ibara_result'
SCREEN_NAME = '茸茨跃动胜利页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class IbaraResultUI(UI):
    colorPatterns_茸茨跃动胜利 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f9e4bb', 'points': [[12, 10, '#d3a674'], [8, 0, '#fee9b7'], [11, 3, '#c88d4e'], [5, 10, '#e7d3a1'], [11, 15, '#f6edc6'], [0, 2, '#fcf3e2'], [6, 10, '#cb9b58'], [13, 10, '#b58042'], [10, 17, '#f9e8b4']], 'tolerance': 15})
    settlements_茸茨跃动胜利 = JCustomRecognition(roi=(40, 18, 1206, 486), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f9e4bb', 'points': [[12, 10, '#d3a674'], [8, 0, '#fee9b7'], [11, 3, '#c88d4e'], [5, 10, '#e7d3a1'], [11, 15, '#f6edc6'], [0, 2, '#fcf3e2'], [6, 10, '#cb9b58'], [13, 10, '#b58042'], [10, 17, '#f9e8b4']], 'tolerance': 15})

LOCATORS = IbaraResultUI.locators()

LEGACY = {('结算', 'colorPatterns/茸茨跃动胜利'): 'colorPatterns_茸茨跃动胜利', ('结算', 'settlements/茸茨跃动胜利'): 'settlements_茸茨跃动胜利'}

SETTLEMENTS = {'settlements_茸茨跃动胜利': {'areas': [(978, 222, 211, 274)], 'method': 1}}
