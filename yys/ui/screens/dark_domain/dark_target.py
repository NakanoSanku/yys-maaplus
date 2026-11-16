"""狭间暗域敌人详情页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'dark_target'
SCREEN_NAME = '狭间暗域敌人详情页'
SCENARIO = 'dark_domain'
SCENARIO_NAME = '狭间暗域'
FIXTURES = ()


class DarkTargetUI(UI):
    挑战 = JTemplateMatch(template=['狭间暗域/挑战.png'], roi=(1011, 411, 259, 300), threshold=[0.9])
    蛇魔次数满 = JTemplateMatch(template=['狭间暗域/蛇魔次数满.png'], roi=(438, 241, 399, 81), threshold=[0.8])
    前往 = JTemplateMatch(template=['狭间暗域/前往.png'], roi=(1011, 411, 259, 300), threshold=[0.9])
    红叉图色 = JCustomRecognition(roi=(952, 59, 144, 132), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#c37c8a', 'points': [[3, 10, '#e9cacd'], [23, 31, '#a9375e'], [14, 22, '#eacfcf'], [15, 32, '#892a5c'], [23, 10, '#e9d4d0'], [35, 31, '#7e1e6d'], [22, 3, '#8a2054'], [7, 8, '#e9d3cf'], [16, 36, '#7d1e52']], 'tolerance': 30})
    狭间阵容上锁 = JTemplateMatch(template=['狭间暗域/狭间阵容上锁.png'], roi=(1064, 482, 181, 118), threshold=[0.8])
    狭间阵容解锁 = JTemplateMatch(template=['狭间暗域/狭间阵容解锁.png'], roi=(1064, 482, 181, 118), threshold=[0.8])

LOCATORS = DarkTargetUI.locators()

LEGACY = {('狭间暗域', '前往'): '前往',
 ('狭间暗域', '挑战'): '挑战',
 ('狭间暗域', '狭间阵容上锁'): '狭间阵容上锁',
 ('狭间暗域', '狭间阵容解锁'): '狭间阵容解锁',
 ('狭间暗域', '红叉图色'): '红叉图色',
 ('狭间暗域', '蛇魔次数满'): '蛇魔次数满'}

CLICK_AREAS = {}

METADATA = {'前往': {'region': [1011, 411, 1270, 711], 'template': './img/狭间暗域/前往.bmp', 'threshold': 0.9},
 '挑战': {'region': [1011, 411, 1270, 711], 'template': './img/狭间暗域/挑战.bmp', 'threshold': 0.9},
 '狭间阵容上锁': {'region': [1064, 482, 1245, 600], 'template': './img/狭间暗域/狭间阵容上锁.bmp', 'threshold': 0.8},
 '狭间阵容解锁': {'region': [1064, 482, 1245, 600], 'template': './img/狭间暗域/狭间阵容解锁.bmp', 'threshold': 0.8},
 '红叉图色': {'colorS': [[3, 10, '#e9cacd'],
                     [23, 31, '#a9375e'],
                     [14, 22, '#eacfcf'],
                     [15, 32, '#892a5c'],
                     [23, 10, '#e9d4d0'],
                     [35, 31, '#7e1e6d'],
                     [22, 3, '#8a2054'],
                     [7, 8, '#e9d3cf'],
                     [16, 36, '#7d1e52']],
          'firstColor': '#c37c8a',
          'region': [952, 59, 1096, 191],
          'threshold': 30},
 '蛇魔次数满': {'region': [438, 241, 837, 322], 'template': './img/狭间暗域/蛇魔次数满.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('狭间暗域', '挑战区域'): ['孔雀', '白藏主', '神龙', '黑豹']}

# BEGIN SCREEN CUSTOMIZATIONS
