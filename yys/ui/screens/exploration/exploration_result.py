"""探索数据统计页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'exploration_result'
SCREEN_NAME = '探索数据统计页'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ()

class ExplorationResultUI(UI):
    imageTemplates_数据统计 = JTemplateMatch(template=['结算/数据统计.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    colorPatterns_探索数据统计 = JCustomRecognition(roi=(15, 5, 174, 706), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#2f2119', 'points': [[6, 21, '#6a5036'], [15, 5, '#3c2b20'], [7, 20, '#8f6c47'], [19, 5, '#af8b5f'], [15, 15, '#836041'], [15, 0, '#3b291f'], [13, 12, '#a98154'], [1, 6, '#8b6f4c'], [13, 5, '#3d2b20'], [2, 4, '#b18e61']], 'tolerance': 15})
    settlements_经验本结算 = JCustomRecognition(roi=(115, 606, 365, 93), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f6e43d', 'points': [[0, 4, '#f7e731'], [0, 9, '#f1d110'], [0, 1, '#f8ee3d'], [0, 6, '#f7e721'], [88, -10, '#d3c8b2'], [88, -5, '#d7c7b2'], [89, -7, '#d7c7b2'], [88, -4, '#d7c7b2'], [90, -7, '#d7c7b2']], 'tolerance': 15})
    settlements_探索结算 = JTemplateMatch(template=['结算/数据统计.png'], roi=(7, 1, 295, 711), threshold=[0.8])
    settlements_探索结算_图色 = JCustomRecognition(roi=(15, 5, 174, 706), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#2f2119', 'points': [[6, 21, '#6a5036'], [15, 5, '#3c2b20'], [7, 20, '#8f6c47'], [19, 5, '#af8b5f'], [15, 15, '#836041'], [15, 0, '#3b291f'], [13, 12, '#a98154'], [1, 6, '#8b6f4c'], [13, 5, '#3d2b20'], [2, 4, '#b18e61']], 'tolerance': 15})

LOCATORS = ExplorationResultUI.locators()

LEGACY = {('结算', 'colorPatterns/探索数据统计'): 'colorPatterns_探索数据统计',
 ('结算', 'imageTemplates/数据统计'): 'imageTemplates_数据统计',
 ('结算', 'settlements/探索结算'): 'settlements_探索结算',
 ('结算', 'settlements/探索结算_图色'): 'settlements_探索结算_图色',
 ('结算', 'settlements/经验本结算'): 'settlements_经验本结算'}

SETTLEMENTS = {'settlements_探索结算': {'areas': [(872, 263, 391, 365)], 'method': 1},
 'settlements_探索结算_图色': {'areas': [(872, 263, 391, 365)], 'method': 1},
 'settlements_经验本结算': {'areas': [(884, 94, 382, 436), (298, 567, 478, 146)], 'method': 1}}
