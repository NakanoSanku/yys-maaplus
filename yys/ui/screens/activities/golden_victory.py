"""藏金台阁胜利页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'golden_victory'
SCREEN_NAME = '藏金台阁胜利页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class GoldenVictoryUI(UI):
    colorPatterns_藏金台阁胜利 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e9daa0', 'points': [[6, 0, '#e8d9a1'], [2, 30, '#d0b980'], [22, 26, '#d4be84'], [10, 4, '#584633'], [11, 28, '#cebd83'], [10, 17, '#b8a370'], [15, 26, '#d4bf84'], [9, 18, '#a79468'], [16, 8, '#e4d49a']], 'tolerance': 15})
    settlements_藏金台阁胜利 = JCustomRecognition(roi=(40, 18, 1206, 486), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e9daa0', 'points': [[6, 0, '#e8d9a1'], [2, 30, '#d0b980'], [22, 26, '#d4be84'], [10, 4, '#584633'], [11, 28, '#cebd83'], [10, 17, '#b8a370'], [15, 26, '#d4bf84'], [9, 18, '#a79468'], [16, 8, '#e4d49a']], 'tolerance': 15})

LOCATORS = GoldenVictoryUI.locators()

LEGACY = {('结算', 'colorPatterns/藏金台阁胜利'): 'colorPatterns_藏金台阁胜利', ('结算', 'settlements/藏金台阁胜利'): 'settlements_藏金台阁胜利'}

CLICK_AREAS = {}

METADATA = {'colorPatterns_藏金台阁胜利': {'colorS': [[6, 0, '#e8d9a1'],
                                     [2, 30, '#d0b980'],
                                     [22, 26, '#d4be84'],
                                     [10, 4, '#584633'],
                                     [11, 28, '#cebd83'],
                                     [10, 17, '#b8a370'],
                                     [15, 26, '#d4bf84'],
                                     [9, 18, '#a79468'],
                                     [16, 8, '#e4d49a']],
                          'firstColor': '#e9daa0',
                          'threshold': 15},
 'settlements_藏金台阁胜利': {'colorS': [[6, 0, '#e8d9a1'],
                                   [2, 30, '#d0b980'],
                                   [22, 26, '#d4be84'],
                                   [10, 4, '#584633'],
                                   [11, 28, '#cebd83'],
                                   [10, 17, '#b8a370'],
                                   [15, 26, '#d4bf84'],
                                   [9, 18, '#a79468'],
                                   [16, 8, '#e4d49a']],
                        'firstColor': '#e9daa0',
                        'region': [40, 18, 1246, 504],
                        'threshold': 15}}

SETTLEMENTS = {'settlements_藏金台阁胜利': {'areas': [(978, 222, 211, 274)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
