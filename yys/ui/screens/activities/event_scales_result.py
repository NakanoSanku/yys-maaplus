"""活动结算蛇皮页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'event_scales_result'
SCREEN_NAME = '活动结算蛇皮页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class EventScalesResultUI(UI):
    colorPatterns_活动结算蛇皮 = JCustomRecognition(roi=(65, 87, 1171, 278), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#5d16a3', 'points': [[7, 1, '#6914b8'], [4, 0, '#5f14a5'], [9, 4, '#523e5c'], [6, 4, '#4f3b58'], [2, 0, '#5d15a3'], [7, 8, '#533d5c'], [2, 12, '#37283e'], [10, 5, '#584163'], [11, 11, '#5c436b']], 'tolerance': 20})
    settlements_活动结算蛇皮 = JCustomRecognition(roi=(65, 87, 1171, 278), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#5d16a3', 'points': [[7, 1, '#6914b8'], [4, 0, '#5f14a5'], [9, 4, '#523e5c'], [6, 4, '#4f3b58'], [2, 0, '#5d15a3'], [7, 8, '#533d5c'], [2, 12, '#37283e'], [10, 5, '#584163'], [11, 11, '#5c436b']], 'tolerance': 20})

LOCATORS = EventScalesResultUI.locators()

LEGACY = {('结算', 'colorPatterns/活动结算蛇皮'): 'colorPatterns_活动结算蛇皮', ('结算', 'settlements/活动结算蛇皮'): 'settlements_活动结算蛇皮'}

SETTLEMENTS = {'settlements_活动结算蛇皮': {'areas': [(1183, 98, 90, 488)], 'method': 1}}
