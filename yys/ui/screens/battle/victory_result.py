"""通用胜利结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'victory_result'
SCREEN_NAME = '通用胜利结算页'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class VictoryResultUI(UI):
    imageTemplates_通用胜利结算 = JTemplateMatch(template=['结算/通用胜利结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    imageTemplates_副本胜利 = JTemplateMatch(template=['结算/副本胜利.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    colorPatterns_通用胜利图色 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#892014', 'points': [[9, 23, '#9b291d'], [22, 28, '#9d2f23'], [11, 8, '#8c3026'], [13, 12, '#d0c0ac'], [22, 11, '#d0c1ad'], [16, 2, '#79170f'], [6, 1, '#7f1910'], [35, 20, '#861a11'], [12, 17, '#d0c0ac'], [9, 8, '#ab6454'], [35, 14, '#891e15']], 'tolerance': 15})
    settlements_通用胜利图色 = JCustomRecognition(roi=(40, 18, 1206, 486), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#892014', 'points': [[9, 23, '#9b291d'], [22, 28, '#9d2f23'], [11, 8, '#8c3026'], [13, 12, '#d0c0ac'], [22, 11, '#d0c1ad'], [16, 2, '#79170f'], [6, 1, '#7f1910'], [35, 20, '#861a11'], [12, 17, '#d0c0ac'], [9, 8, '#ab6454'], [35, 14, '#891e15']], 'tolerance': 15})
    settlements_通用胜利结算 = JCustomRecognition(roi=(40, 18, 1206, 486), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['结算/通用胜利结算.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    settlements_副本胜利 = JTemplateMatch(template=['结算/副本胜利.png'], roi=(23, 19, 130, 111), threshold=[0.8])

LOCATORS = VictoryResultUI.locators()

LEGACY = {('结算', 'colorPatterns/通用胜利图色'): 'colorPatterns_通用胜利图色',
 ('结算', 'imageTemplates/副本胜利'): 'imageTemplates_副本胜利',
 ('结算', 'imageTemplates/通用胜利结算'): 'imageTemplates_通用胜利结算',
 ('结算', 'settlements/副本胜利'): 'settlements_副本胜利',
 ('结算', 'settlements/通用胜利图色'): 'settlements_通用胜利图色',
 ('结算', 'settlements/通用胜利结算'): 'settlements_通用胜利结算'}

CLICK_AREAS = {}

METADATA = {'colorPatterns_通用胜利图色': {'colorS': [[9, 23, '#9b291d'],
                                     [22, 28, '#9d2f23'],
                                     [11, 8, '#8c3026'],
                                     [13, 12, '#d0c0ac'],
                                     [22, 11, '#d0c1ad'],
                                     [16, 2, '#79170f'],
                                     [6, 1, '#7f1910'],
                                     [35, 20, '#861a11'],
                                     [12, 17, '#d0c0ac'],
                                     [9, 8, '#ab6454'],
                                     [35, 14, '#891e15']],
                          'firstColor': '#892014',
                          'threshold': 15},
 'imageTemplates_副本胜利': {'template': './img/结算/副本胜利.bmp'},
 'imageTemplates_通用胜利结算': {'template': './img/结算/通用胜利结算.bmp'},
 'settlements_副本胜利': {'region': [23, 19, 153, 130], 'template': './img/结算/副本胜利.bmp', 'threshold': 0.8},
 'settlements_通用胜利图色': {'colorS': [[9, 23, '#9b291d'],
                                   [22, 28, '#9d2f23'],
                                   [11, 8, '#8c3026'],
                                   [13, 12, '#d0c0ac'],
                                   [22, 11, '#d0c1ad'],
                                   [16, 2, '#79170f'],
                                   [6, 1, '#7f1910'],
                                   [35, 20, '#861a11'],
                                   [12, 17, '#d0c0ac'],
                                   [9, 8, '#ab6454'],
                                   [35, 14, '#891e15']],
                        'firstColor': '#892014',
                        'region': [40, 18, 1246, 504],
                        'threshold': 15},
 'settlements_通用胜利结算': {'isColor': True,
                        'region': [40, 18, 1246, 504],
                        'template': './img/结算/通用胜利结算.bmp',
                        'threshold': 0.8}}

SETTLEMENTS = {'settlements_副本胜利': {'areas': [(1009, 517, 264, 195), (1149, 395, 113, 300)], 'method': 1},
 'settlements_通用胜利图色': {'areas': [(978, 222, 211, 274)], 'method': 1},
 'settlements_通用胜利结算': {'areas': [(978, 222, 211, 274)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
