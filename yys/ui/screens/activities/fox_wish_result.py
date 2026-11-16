"""灵狐寄愿胜利页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'fox_wish_result'
SCREEN_NAME = '灵狐寄愿胜利页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class FoxWishResultUI(UI):
    colorPatterns_灵狐寄愿胜利 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fceccd', 'points': [[10, 11, '#b27f45'], [10, 0, '#e2d7ba'], [8, 4, '#b68c5b'], [6, 17, '#fdf3c9'], [16, 8, '#f6dfad'], [7, 5, '#ba915e'], [2, 15, '#f9e6b1'], [8, 11, '#b3a28c'], [6, 2, '#e1be7e'], [16, 16, '#fcebc3'], [14, 3, '#fcf4d9']], 'tolerance': 15})
    settlements_灵狐寄愿胜利 = JCustomRecognition(roi=(40, 18, 1206, 486), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fceccd', 'points': [[10, 11, '#b27f45'], [10, 0, '#e2d7ba'], [8, 4, '#b68c5b'], [6, 17, '#fdf3c9'], [16, 8, '#f6dfad'], [7, 5, '#ba915e'], [2, 15, '#f9e6b1'], [8, 11, '#b3a28c'], [6, 2, '#e1be7e'], [16, 16, '#fcebc3'], [14, 3, '#fcf4d9']], 'tolerance': 15})

LOCATORS = FoxWishResultUI.locators()

LEGACY = {('结算', 'colorPatterns/灵狐寄愿胜利'): 'colorPatterns_灵狐寄愿胜利', ('结算', 'settlements/灵狐寄愿胜利'): 'settlements_灵狐寄愿胜利'}

CLICK_AREAS = {}

METADATA = {'colorPatterns_灵狐寄愿胜利': {'colorS': [[10, 11, '#b27f45'],
                                     [10, 0, '#e2d7ba'],
                                     [8, 4, '#b68c5b'],
                                     [6, 17, '#fdf3c9'],
                                     [16, 8, '#f6dfad'],
                                     [7, 5, '#ba915e'],
                                     [2, 15, '#f9e6b1'],
                                     [8, 11, '#b3a28c'],
                                     [6, 2, '#e1be7e'],
                                     [16, 16, '#fcebc3'],
                                     [14, 3, '#fcf4d9']],
                          'firstColor': '#fceccd',
                          'threshold': 15},
 'settlements_灵狐寄愿胜利': {'colorS': [[10, 11, '#b27f45'],
                                   [10, 0, '#e2d7ba'],
                                   [8, 4, '#b68c5b'],
                                   [6, 17, '#fdf3c9'],
                                   [16, 8, '#f6dfad'],
                                   [7, 5, '#ba915e'],
                                   [2, 15, '#f9e6b1'],
                                   [8, 11, '#b3a28c'],
                                   [6, 2, '#e1be7e'],
                                   [16, 16, '#fcebc3'],
                                   [14, 3, '#fcf4d9']],
                        'firstColor': '#fceccd',
                        'region': [40, 18, 1246, 504],
                        'threshold': 15}}

SETTLEMENTS = {'settlements_灵狐寄愿胜利': {'areas': [(978, 222, 211, 274)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
