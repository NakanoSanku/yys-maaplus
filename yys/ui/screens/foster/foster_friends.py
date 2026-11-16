"""寄养好友列表。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_friends'
SCREEN_NAME = '寄养好友列表'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()


class FosterFriendsUI(UI):
    好友寄养界面 = JCustomRecognition(roi=(316, 3, 766, 147), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['阴阳寮/寄养/好友寄养界面.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    结界好友位 = JTemplateMatch(template=['阴阳寮/寄养/结界好友位.png'], roi=(953, 35, 285, 120), threshold=[0.8])
    结界卡好友界面 = JTemplateMatch(template=['阴阳寮/寄养/好友.png'], roi=(199, 71, 277, 116), threshold=[0.8])
    跨区好友界面 = JTemplateMatch(template=['阴阳寮/寄养/跨区一.png'], roi=(199, 71, 277, 116), threshold=[0.8])
    寄养返回 = JTemplateMatch(template=['公用/退出1.png'], roi=(3, 3, 166, 98), threshold=[0.8])

LOCATORS = FosterFriendsUI.locators()

LEGACY = {('寄养', '好友寄养界面'): '好友寄养界面',
 ('寄养', '寄养返回'): '寄养返回',
 ('寄养', '结界卡好友界面'): '结界卡好友界面',
 ('寄养', '结界好友位'): '结界好友位',
 ('寄养', '跨区好友界面'): '跨区好友界面'}

CLICK_AREAS = {}

METADATA = {'好友寄养界面': {'isColor': True,
            'region': [316, 3, 1082, 150],
            'template': './img/阴阳寮/寄养/好友寄养界面.bmp',
            'threshold': 0.8},
 '寄养返回': {'region': [3, 3, 169, 101], 'template': './img/公用/退出1.png', 'threshold': 0.8},
 '结界卡好友界面': {'region': [199, 71, 476, 187], 'template': './img/阴阳寮/寄养/好友.bmp', 'threshold': 0.8},
 '结界好友位': {'region': [953, 35, 1238, 155], 'template': './img/阴阳寮/寄养/结界好友位.bmp', 'threshold': 0.8},
 '跨区好友界面': {'region': [199, 71, 476, 187], 'template': './img/阴阳寮/寄养/跨区一.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('寄养', '结界卡点击矩形'): [[328, 179, 610, 260], [324, 284, 613, 370], [333, 392, 612, 475], [333, 500, 610, 584]]}

# BEGIN SCREEN CUSTOMIZATIONS
