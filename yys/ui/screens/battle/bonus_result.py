"""加成结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bonus_result'
SCREEN_NAME = '加成结算页'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BonusResultUI(UI):
    imageTemplates_加成结算 = JTemplateMatch(template=['结算/加成结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    colorPatterns_加成结算通用 = JCustomRecognition(roi=(115, 606, 365, 93), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f6e43d', 'points': [[0, 4, '#f7e731'], [0, 9, '#f1d110'], [0, 1, '#f8ee3d'], [0, 6, '#f7e721'], [88, -10, '#d3c8b2'], [88, -5, '#d7c7b2'], [89, -7, '#d7c7b2'], [88, -4, '#d7c7b2'], [90, -7, '#d7c7b2']], 'tolerance': 15})
    colorPatterns_加成结算 = JCustomRecognition(roi=(122, 612, 344, 89), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f2d816', 'points': [[0, 10, '#df9e02'], [5, 0, '#f8f22b'], [1, 8, '#e29903'], [1, 5, '#f7e721'], [5, 5, '#f7e720'], [4, 6, '#f7e720'], [6, 3, '#f1d924'], [3, 12, '#c7c131'], [0, 9, '#de9300'], [1, 4, '#f7e721']], 'tolerance': 15})
    settlements_加成结算_图色 = JCustomRecognition(roi=(122, 612, 344, 89), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f2d816', 'points': [[0, 10, '#df9e02'], [5, 0, '#f8f22b'], [1, 8, '#e29903'], [1, 5, '#f7e721'], [5, 5, '#f7e720'], [4, 6, '#f7e720'], [6, 3, '#f1d924'], [3, 12, '#c7c131'], [0, 9, '#de9300'], [1, 4, '#f7e721']], 'tolerance': 15})
    settlements_探查结算 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(305, 351, 558, 331), threshold=[0.8])
    settlements_寮突加成结算 = JTemplateMatch(template=['结算/加成结算.png'], roi=(155, 643, 246, 42), threshold=[0.8])
    settlements_个突加成结算 = JCustomRecognition(roi=(115, 606, 365, 93), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f6e43d', 'points': [[0, 4, '#f7e731'], [0, 9, '#f1d110'], [0, 1, '#f8ee3d'], [0, 6, '#f7e721'], [88, -10, '#d3c8b2'], [88, -5, '#d7c7b2'], [89, -7, '#d7c7b2'], [88, -4, '#d7c7b2'], [90, -7, '#d7c7b2']], 'tolerance': 15})
    settlements_觉醒副本结算 = JTemplateMatch(template=['结算/副本胜利.png'], roi=(20, 31, 464, 656), threshold=[0.8])
    settlements_加成结算 = JTemplateMatch(template=['结算/加成结算.png'], roi=(155, 643, 246, 42), threshold=[0.8])

LOCATORS = BonusResultUI.locators()

LEGACY = {('结算', 'colorPatterns/加成结算'): 'colorPatterns_加成结算',
 ('结算', 'colorPatterns/加成结算通用'): 'colorPatterns_加成结算通用',
 ('结算', 'imageTemplates/加成结算'): 'imageTemplates_加成结算',
 ('结算', 'settlements/个突加成结算'): 'settlements_个突加成结算',
 ('结算', 'settlements/加成结算'): 'settlements_加成结算',
 ('结算', 'settlements/加成结算_图色'): 'settlements_加成结算_图色',
 ('结算', 'settlements/寮突加成结算'): 'settlements_寮突加成结算',
 ('结算', 'settlements/探查结算'): 'settlements_探查结算',
 ('结算', 'settlements/觉醒副本结算'): 'settlements_觉醒副本结算'}

CLICK_AREAS = {}

METADATA = {'colorPatterns_加成结算': {'colorS': [[0, 10, '#df9e02'],
                                   [5, 0, '#f8f22b'],
                                   [1, 8, '#e29903'],
                                   [1, 5, '#f7e721'],
                                   [5, 5, '#f7e720'],
                                   [4, 6, '#f7e720'],
                                   [6, 3, '#f1d924'],
                                   [3, 12, '#c7c131'],
                                   [0, 9, '#de9300'],
                                   [1, 4, '#f7e721']],
                        'firstColor': '#f2d816',
                        'region': [122, 612, 466, 701],
                        'threshold': 15},
 'colorPatterns_加成结算通用': {'colorS': [[0, 4, '#f7e731'],
                                     [0, 9, '#f1d110'],
                                     [0, 1, '#f8ee3d'],
                                     [0, 6, '#f7e721'],
                                     [88, -10, '#d3c8b2'],
                                     [88, -5, '#d7c7b2'],
                                     [89, -7, '#d7c7b2'],
                                     [88, -4, '#d7c7b2'],
                                     [90, -7, '#d7c7b2']],
                          'firstColor': '#f6e43d',
                          'region': [115, 606, 480, 699],
                          'threshold': 15},
 'imageTemplates_加成结算': {'template': './img/结算/加成结算.bmp'},
 'settlements_个突加成结算': {'colorS': [[0, 4, '#f7e731'],
                                   [0, 9, '#f1d110'],
                                   [0, 1, '#f8ee3d'],
                                   [0, 6, '#f7e721'],
                                   [88, -10, '#d3c8b2'],
                                   [88, -5, '#d7c7b2'],
                                   [89, -7, '#d7c7b2'],
                                   [88, -4, '#d7c7b2'],
                                   [90, -7, '#d7c7b2']],
                        'firstColor': '#f6e43d',
                        'region': [115, 606, 480, 699],
                        'threshold': 15},
 'settlements_加成结算': {'region': [155, 643, 401, 685], 'template': './img/结算/加成结算.bmp', 'threshold': 0.8},
 'settlements_加成结算_图色': {'colorS': [[0, 10, '#df9e02'],
                                    [5, 0, '#f8f22b'],
                                    [1, 8, '#e29903'],
                                    [1, 5, '#f7e721'],
                                    [5, 5, '#f7e720'],
                                    [4, 6, '#f7e720'],
                                    [6, 3, '#f1d924'],
                                    [3, 12, '#c7c131'],
                                    [0, 9, '#de9300'],
                                    [1, 4, '#f7e721']],
                         'firstColor': '#f2d816',
                         'region': [122, 612, 466, 701],
                         'threshold': 15},
 'settlements_寮突加成结算': {'region': [155, 643, 401, 685], 'template': './img/结算/加成结算.bmp', 'threshold': 0.8},
 'settlements_探查结算': {'region': [305, 351, 863, 682], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8},
 'settlements_觉醒副本结算': {'region': [20, 31, 484, 687], 'template': './img/结算/副本胜利.bmp', 'threshold': 0.8}}

SETTLEMENTS = {'settlements_个突加成结算': {'areas': [(1136, 280, 52, 260), (55, 430, 84, 164), (114, 34, 353, 97)], 'method': 1},
 'settlements_加成结算': {'areas': [(1143, 485, 121, 104), (1145, 167, 45, 528)], 'method': 1},
 'settlements_加成结算_图色': {'areas': [(1012, 126, 245, 401)], 'method': 1},
 'settlements_寮突加成结算': {'areas': [(1087, 151, 102, 506), (109, 127, 123, 421)], 'method': 1},
 'settlements_探查结算': {'areas': [(380, 634, 392, 75)], 'method': 1},
 'settlements_觉醒副本结算': {'areas': [(898, 326, 374, 228)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
