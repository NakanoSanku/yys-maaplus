"""庭院事务任务列表。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'agency'
SCREEN_NAME = '庭院事务任务列表'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ('tests/fixtures/live/round3_courtyard_agency/expected.json',)


class AgencyUI(UI):
    日常未点击 = JCustomRecognition(roi=(1104, 95, 161, 128), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#8e6941', 'points': [[28, 8, '#997248'], [29, 25, '#966d44'], [4, 30, '#987148'], [33, 22, '#997249'], [18, 36, '#926340'], [11, 5, '#987147'], [33, 32, '#956d44'], [49, 44, '#986f46'], [11, 6, '#987147']], 'tolerance': 15})
    日常已点击 = JCustomRecognition(roi=(1104, 95, 161, 128), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f7c792', 'points': [[46, 5, '#fbc791'], [52, 19, '#ad6d4a'], [62, 11, '#dda26e'], [27, 1, '#fac389'], [30, 45, '#f9bf81'], [47, 37, '#f9bf81'], [63, 43, '#fac185'], [18, 15, '#ebb078'], [9, 23, '#fac891']], 'tolerance': 15})
    一键完成 = JCustomRecognition(roi=(1045, 535, 221, 184), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e1672b', 'points': [[34, 20, '#f99c4a'], [71, 11, '#fff8e8'], [58, 30, '#fa9f4c'], [22, 2, '#fff8e8'], [53, 37, '#fda756'], [47, 18, '#eacbbb'], [64, 15, '#ac4332'], [67, 10, '#bc6655'], [0, 20, '#f69342']], 'tolerance': 15})
    庭院事务欧皇红叉 = JCustomRecognition(roi=(924, 47, 180, 138), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e3b8bd', 'points': [[12, 21, '#e1a3ad'], [19, 7, '#e9d4d1'], [27, 24, '#e4c9c9'], [5, 15, '#ba3e5e'], [26, 19, '#a13978'], [28, 15, '#933274'], [22, 2, '#e3bec1'], [8, 22, '#e7cfcf'], [18, 24, '#ad2b5a']], 'tolerance': 15})
    庭院事务完成 = JTemplateMatch(template=['一键每日/完成.png'], roi=(938, 126, 180, 100), threshold=[0.85])
    返回 = JCustomRecognition(roi=(1, 2, 91, 92), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#b38960', 'points': [[30, 24, '#b47c47'], [11, 32, '#a5774c'], [3, 25, '#a4784d'], [5, 19, '#ba8149'], [18, 9, '#f2de9e'], [16, 10, '#f3e09f'], [12, 24, '#be8445'], [26, 7, '#ce9458'], [31, 10, '#b07a48']], 'tolerance': 15})

LOCATORS = AgencyUI.locators()

LEGACY = {('庭院事务', '一键完成'): '一键完成',
 ('庭院事务', '庭院事务完成'): '庭院事务完成',
 ('庭院事务', '庭院事务欧皇红叉'): '庭院事务欧皇红叉',
 ('庭院事务', '日常已点击'): '日常已点击',
 ('庭院事务', '日常未点击'): '日常未点击',
 ('庭院事务', '返回'): '返回'}

CLICK_AREAS = {}

METADATA = {'一键完成': {'colorS': [[34, 20, '#f99c4a'],
                     [71, 11, '#fff8e8'],
                     [58, 30, '#fa9f4c'],
                     [22, 2, '#fff8e8'],
                     [53, 37, '#fda756'],
                     [47, 18, '#eacbbb'],
                     [64, 15, '#ac4332'],
                     [67, 10, '#bc6655'],
                     [0, 20, '#f69342']],
          'firstColor': '#e1672b',
          'region': [1045, 535, 1266, 719],
          'template': '一键完成',
          'threshold': 15},
 '庭院事务完成': {'region': [938, 126, 1118, 226], 'template': './img/一键每日/完成.bmp', 'threshold': 0.85},
 '庭院事务欧皇红叉': {'colorS': [[12, 21, '#e1a3ad'],
                         [19, 7, '#e9d4d1'],
                         [27, 24, '#e4c9c9'],
                         [5, 15, '#ba3e5e'],
                         [26, 19, '#a13978'],
                         [28, 15, '#933274'],
                         [22, 2, '#e3bec1'],
                         [8, 22, '#e7cfcf'],
                         [18, 24, '#ad2b5a']],
              'firstColor': '#e3b8bd',
              'region': [924, 47, 1104, 185],
              'template': '庭院事务欧皇红叉',
              'threshold': 15},
 '日常已点击': {'colorS': [[46, 5, '#fbc791'],
                      [52, 19, '#ad6d4a'],
                      [62, 11, '#dda26e'],
                      [27, 1, '#fac389'],
                      [30, 45, '#f9bf81'],
                      [47, 37, '#f9bf81'],
                      [63, 43, '#fac185'],
                      [18, 15, '#ebb078'],
                      [9, 23, '#fac891']],
           'firstColor': '#f7c792',
           'region': [1104, 95, 1265, 223],
           'template': '日常已点击',
           'threshold': 15},
 '日常未点击': {'colorS': [[28, 8, '#997248'],
                      [29, 25, '#966d44'],
                      [4, 30, '#987148'],
                      [33, 22, '#997249'],
                      [18, 36, '#926340'],
                      [11, 5, '#987147'],
                      [33, 32, '#956d44'],
                      [49, 44, '#986f46'],
                      [11, 6, '#987147']],
           'firstColor': '#8e6941',
           'region': [1104, 95, 1265, 223],
           'template': '日常未点击',
           'threshold': 15},
 '返回': {'colorS': [[30, 24, '#b47c47'],
                   [11, 32, '#a5774c'],
                   [3, 25, '#a4784d'],
                   [5, 19, '#ba8149'],
                   [18, 9, '#f2de9e'],
                   [16, 10, '#f3e09f'],
                   [12, 24, '#be8445'],
                   [26, 7, '#ce9458'],
                   [31, 10, '#b07a48']],
        'firstColor': '#b38960',
        'region': [1, 2, 92, 94],
        'template': '返回',
        'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class AgencyUI(AgencyUI):
    agency_rows = JOCR(roi=(380, 110, 730, 555), expected=['.*'], threshold=0.9)
    事务已完成 = JTemplateMatch(template=['live/agency_completed_stamp.png'], roi=(966, 114, 144, 551), threshold=[0.9])

LOCATORS = AgencyUI.locators()
