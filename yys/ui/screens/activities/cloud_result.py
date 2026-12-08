"""登云问翠胜利页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'cloud_result'
SCREEN_NAME = '登云问翠胜利页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class CloudResultUI(UI):
    colorPatterns_登云问翠胜利 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#a5af87', 'points': [[1, -1, '#bac596'], [-4, -1, '#f4ffbe'], [-8, 5, '#dae5ad'], [-2, 0, '#f3febd'], [-2, 4, '#dce5a9'], [-3, 1, '#e8f3b6'], [-2, 4, '#dce5a9'], [4, -3, '#f2fdb6'], [-2, 2, '#9aa484'], [1, 3, '#ecf4b8'], [6, -7, '#f8feb7']], 'tolerance': 15})
    settlements_登云问翠胜利 = JCustomRecognition(roi=(40, 18, 1206, 486), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#a5af87', 'points': [[1, -1, '#bac596'], [-4, -1, '#f4ffbe'], [-8, 5, '#dae5ad'], [-2, 0, '#f3febd'], [-2, 4, '#dce5a9'], [-3, 1, '#e8f3b6'], [-2, 4, '#dce5a9'], [4, -3, '#f2fdb6'], [-2, 2, '#9aa484'], [1, 3, '#ecf4b8'], [6, -7, '#f8feb7']], 'tolerance': 15})

LOCATORS = CloudResultUI.locators()

LEGACY = {('结算', 'colorPatterns/登云问翠胜利'): 'colorPatterns_登云问翠胜利', ('结算', 'settlements/登云问翠胜利'): 'settlements_登云问翠胜利'}

SETTLEMENTS = {'settlements_登云问翠胜利': {'areas': [(978, 222, 211, 274)], 'method': 1}}
