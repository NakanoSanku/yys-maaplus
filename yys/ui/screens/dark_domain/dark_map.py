"""狭间暗域地图。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'dark_map'
SCREEN_NAME = '狭间暗域地图'
SCENARIO = 'dark_domain'
SCENARIO_NAME = '狭间暗域'
FIXTURES = ()


class DarkMapUI(UI):
    战报 = JCustomRecognition(roi=(1171, 344, 98, 106), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['狭间暗域/战报.png'], 'thresholds': [0.9], 'tolerance': 50, 'samples': 1, 'ratio': 0.7})
    小怪 = JTemplateMatch(template=['狭间暗域/小怪.png'], roi=(406, 510, 229, 144), threshold=[0.9])
    进攻中图色 = JCustomRecognition(roi=(532, 53, 246, 52), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#998b7c', 'points': [[154, -1, '#817d6e'], [116, 2, '#c6c2b9'], [116, 9, '#d1cec3'], [72, -6, '#ece7d6'], [72, 10, '#e9e5d4'], [33, 10, '#b3ada9'], [27, 10, '#d6d1c5'], [21, 2, '#f7f2e0'], [31, 2, '#f0ebda']], 'tolerance': 30})
    挑战结束 = JTemplateMatch(template=['狭间暗域/挑战结束.png'], roi=(532, 53, 246, 52), threshold=[0.8])
    返回庭院图色 = JCustomRecognition(roi=(64, 20, 103, 94), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f3e8b1', 'points': [[20, 18, '#fef39b'], [2, 25, '#f8e190'], [20, 9, '#d4b57d'], [17, 13, '#f1e39d'], [5, 0, '#f7e9b3'], [25, 11, '#d4b881'], [24, 16, '#ba8a58'], [13, 6, '#f9eeb6'], [5, 17, '#ac7a4e']], 'tolerance': 30})

LOCATORS = DarkMapUI.locators()

LEGACY = {('狭间暗域', '小怪'): '小怪',
 ('狭间暗域', '战报'): '战报',
 ('狭间暗域', '挑战结束'): '挑战结束',
 ('狭间暗域', '返回庭院图色'): '返回庭院图色',
 ('狭间暗域', '进攻中图色'): '进攻中图色'}

CLICK_AREAS = {}

METADATA = {'小怪': {'region': [406, 510, 635, 654], 'template': './img/狭间暗域/小怪.bmp', 'threshold': 0.9},
 '战报': {'colorThreshold': 50,
        'isColor': True,
        'region': [1171, 344, 1269, 450],
        'template': './img/狭间暗域/战报.bmp',
        'threshold': 0.9},
 '挑战结束': {'region': [532, 53, 778, 105], 'template': './img/狭间暗域/挑战结束.bmp', 'threshold': 0.8},
 '返回庭院图色': {'colorS': [[20, 18, '#fef39b'],
                       [2, 25, '#f8e190'],
                       [20, 9, '#d4b57d'],
                       [17, 13, '#f1e39d'],
                       [5, 0, '#f7e9b3'],
                       [25, 11, '#d4b881'],
                       [24, 16, '#ba8a58'],
                       [13, 6, '#f9eeb6'],
                       [5, 17, '#ac7a4e']],
            'firstColor': '#f3e8b1',
            'region': [64, 20, 167, 114],
            'threshold': 30},
 '进攻中图色': {'colorS': [[154, -1, '#817d6e'],
                      [116, 2, '#c6c2b9'],
                      [116, 9, '#d1cec3'],
                      [72, -6, '#ece7d6'],
                      [72, 10, '#e9e5d4'],
                      [33, 10, '#b3ada9'],
                      [27, 10, '#d6d1c5'],
                      [21, 2, '#f7f2e0'],
                      [31, 2, '#f0ebda']],
           'firstColor': '#998b7c',
           'region': [532, 53, 778, 105],
           'threshold': 30}}

SETTLEMENTS = {}

DATA = {('狭间暗域', '怪物区域'): {'0': [680, 151, 758, 231],
                    '1': [534, 293, 614, 372],
                    '2': [845, 293, 922, 372],
                    '3': [442, 414, 520, 494],
                    '4': [682, 414, 762, 494],
                    '5': [925, 414, 1005, 495]},
 ('狭间暗域', '蛇魔区域'): [460, 538, 544, 622]}

# BEGIN SCREEN CUSTOMIZATIONS
