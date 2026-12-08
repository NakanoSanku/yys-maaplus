"""狭间暗域敌人详情页。"""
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

DATA = {('狭间暗域', '挑战区域'): ['孔雀', '白藏主', '神龙', '黑豹']}
