"""狭间暗域结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'dark_result'
SCREEN_NAME = '狭间暗域结算页'
SCENARIO = 'dark_domain'
SCENARIO_NAME = '狭间暗域'
FIXTURES = ()


class DarkResultUI(UI):
    colorPatterns_狭间暗域结算 = JCustomRecognition(roi=(320, 335, 371, 163), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#44464a', 'points': [[9, 8, '#776f62'], [27, 1, '#564d41'], [7, 16, '#2d3633'], [7, 15, '#251e16'], [32, 13, '#599aa1'], [26, 2, '#22180f'], [13, 10, '#2c2219'], [35, 12, '#7bb8c3'], [20, 13, '#31312c']], 'tolerance': 15})
    settlements_狭间暗域结算 = JCustomRecognition(roi=(320, 335, 371, 163), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#44464a', 'points': [[9, 8, '#776f62'], [27, 1, '#564d41'], [7, 16, '#2d3633'], [7, 15, '#251e16'], [32, 13, '#599aa1'], [26, 2, '#22180f'], [13, 10, '#2c2219'], [35, 12, '#7bb8c3'], [20, 13, '#31312c']], 'tolerance': 15})

LOCATORS = DarkResultUI.locators()

LEGACY = {('结算', 'colorPatterns/狭间暗域结算'): 'colorPatterns_狭间暗域结算', ('结算', 'settlements/狭间暗域结算'): 'settlements_狭间暗域结算'}

CLICK_AREAS = {}

METADATA = {'colorPatterns_狭间暗域结算': {'colorS': [[9, 8, '#776f62'],
                                     [27, 1, '#564d41'],
                                     [7, 16, '#2d3633'],
                                     [7, 15, '#251e16'],
                                     [32, 13, '#599aa1'],
                                     [26, 2, '#22180f'],
                                     [13, 10, '#2c2219'],
                                     [35, 12, '#7bb8c3'],
                                     [20, 13, '#31312c']],
                          'firstColor': '#44464a',
                          'region': [320, 335, 691, 498],
                          'threshold': 15},
 'settlements_狭间暗域结算': {'colorS': [[9, 8, '#776f62'],
                                   [27, 1, '#564d41'],
                                   [7, 16, '#2d3633'],
                                   [7, 15, '#251e16'],
                                   [32, 13, '#599aa1'],
                                   [26, 2, '#22180f'],
                                   [13, 10, '#2c2219'],
                                   [35, 12, '#7bb8c3'],
                                   [20, 13, '#31312c']],
                        'firstColor': '#44464a',
                        'region': [320, 335, 691, 498],
                        'threshold': 15}}

SETTLEMENTS = {'settlements_狭间暗域结算': {'areas': [(920, 306, 321, 385)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
