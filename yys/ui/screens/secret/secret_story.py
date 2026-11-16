"""秘闻对话页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'secret_story'
SCREEN_NAME = '秘闻对话页'
SCENARIO = 'secret'
SCENARIO_NAME = '秘闻副本'
FIXTURES = ()


class SecretStoryUI(UI):
    秘闻剧情界面 = JCustomRecognition(roi=(1112, 232, 133, 181), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#9a833e', 'points': [[2, 85, '#847f77'], [9, 90, '#76766c'], [26, 66, '#aba183'], [10, 75, '#aba69a'], [0, 77, '#84642c'], [22, 79, '#a5a28f'], [5, 69, '#9d8d6e'], [13, 73, '#191817'], [7, 19, '#a39f93']], 'tolerance': 15})
    colorPatterns_秘闻对话 = JCustomRecognition(roi=(18, 504, 1236, 190), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#8c0814', 'points': [[-8, 4, '#890712'], [-10, 0, '#910814'], [-4, -1, '#910815'], [-17, 1, '#8c0812'], [-7, -2, '#8e0813'], [-62, 0, '#f6f0de'], [-76, 0, '#241a11'], [-86, 2, '#564d41'], [-67, 3, '#473e33'], [13, 6, '#810515'], [-6, 2, '#8d0612']], 'tolerance': 25})
    settlements_秘闻对话 = JCustomRecognition(roi=(18, 504, 1236, 190), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#8c0814', 'points': [[-8, 4, '#890712'], [-10, 0, '#910814'], [-4, -1, '#910815'], [-17, 1, '#8c0812'], [-7, -2, '#8e0813'], [-62, 0, '#f6f0de'], [-76, 0, '#241a11'], [-86, 2, '#564d41'], [-67, 3, '#473e33'], [13, 6, '#810515'], [-6, 2, '#8d0612']], 'tolerance': 25})

LOCATORS = SecretStoryUI.locators()

LEGACY = {('秘闻副本', '秘闻剧情界面'): '秘闻剧情界面',
 ('结算', 'colorPatterns/秘闻对话'): 'colorPatterns_秘闻对话',
 ('结算', 'settlements/秘闻对话'): 'settlements_秘闻对话'}

CLICK_AREAS = {}

METADATA = {'colorPatterns_秘闻对话': {'colorS': [[-8, 4, '#890712'],
                                   [-10, 0, '#910814'],
                                   [-4, -1, '#910815'],
                                   [-17, 1, '#8c0812'],
                                   [-7, -2, '#8e0813'],
                                   [-62, 0, '#f6f0de'],
                                   [-76, 0, '#241a11'],
                                   [-86, 2, '#564d41'],
                                   [-67, 3, '#473e33'],
                                   [13, 6, '#810515'],
                                   [-6, 2, '#8d0612']],
                        'firstColor': '#8c0814',
                        'region': [18, 504, 1254, 694],
                        'threshold': 25},
 'settlements_秘闻对话': {'colorS': [[-8, 4, '#890712'],
                                 [-10, 0, '#910814'],
                                 [-4, -1, '#910815'],
                                 [-17, 1, '#8c0812'],
                                 [-7, -2, '#8e0813'],
                                 [-62, 0, '#f6f0de'],
                                 [-76, 0, '#241a11'],
                                 [-86, 2, '#564d41'],
                                 [-67, 3, '#473e33'],
                                 [13, 6, '#810515'],
                                 [-6, 2, '#8d0612']],
                      'firstColor': '#8c0814',
                      'region': [18, 504, 1254, 694],
                      'threshold': 25},
 '秘闻剧情界面': {'colorS': [[2, 85, '#847f77'],
                       [9, 90, '#76766c'],
                       [26, 66, '#aba183'],
                       [10, 75, '#aba69a'],
                       [0, 77, '#84642c'],
                       [22, 79, '#a5a28f'],
                       [5, 69, '#9d8d6e'],
                       [13, 73, '#191817'],
                       [7, 19, '#a39f93']],
            'firstColor': '#9a833e',
            'region': [1112, 232, 1245, 413],
            'template': '秘闻剧情界面',
            'threshold': 15}}

SETTLEMENTS = {'settlements_秘闻对话': {'areas': [(717, 177, 236, 208)], 'method': 1}}

DATA = {('秘闻副本', '秘闻剧情点击区域'): [846, 118, 1066, 323]}

# BEGIN SCREEN CUSTOMIZATIONS
