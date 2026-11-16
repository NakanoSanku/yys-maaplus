"""活动结算蛇皮页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'colorPatterns_活动结算蛇皮': {'colorS': [[7, 1, '#6914b8'],
                                     [4, 0, '#5f14a5'],
                                     [9, 4, '#523e5c'],
                                     [6, 4, '#4f3b58'],
                                     [2, 0, '#5d15a3'],
                                     [7, 8, '#533d5c'],
                                     [2, 12, '#37283e'],
                                     [10, 5, '#584163'],
                                     [11, 11, '#5c436b']],
                          'firstColor': '#5d16a3',
                          'region': [65, 87, 1236, 365],
                          'threshold': 20},
 'settlements_活动结算蛇皮': {'colorS': [[7, 1, '#6914b8'],
                                   [4, 0, '#5f14a5'],
                                   [9, 4, '#523e5c'],
                                   [6, 4, '#4f3b58'],
                                   [2, 0, '#5d15a3'],
                                   [7, 8, '#533d5c'],
                                   [2, 12, '#37283e'],
                                   [10, 5, '#584163'],
                                   [11, 11, '#5c436b']],
                        'firstColor': '#5d16a3',
                        'region': [65, 87, 1236, 365],
                        'threshold': 20}}

SETTLEMENTS = {'settlements_活动结算蛇皮': {'areas': [(1183, 98, 90, 488)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
