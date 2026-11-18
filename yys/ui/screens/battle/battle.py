"""战斗中。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'battle'
SCREEN_NAME = '战斗中'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BattleUI(UI):
    LBS现世_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    血条 = JTemplateMatch(template=['准备和挑战/血条.png'], roi=(6, 264, 1268, 226), threshold=[0.85])
    个人突破_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    准备_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    副本组队_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    战斗内快捷功能 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    副本组队_战斗已停止 = JTemplateMatch(template=['副本/副本组队/战斗已停止.png'], roi=(1, 529, 174, 82), threshold=[0.6])
    局内加成 = JTemplateMatch(template=['副本/加成管理/局内加成.png'], roi=(1002, 35, 188, 126), threshold=[0.7])
    寮突_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.6])
    探索_战斗界面鬼火8 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    斗技_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(215, 678, 92, 38), threshold=[0.8])
    活动_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(222, 676, 85, 41), threshold=[0.8])
    测试_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    清理御魂_战斗已停止 = JTemplateMatch(template=['奉纳御魂/战斗已停止.png'], roi=(1, 529, 174, 82), threshold=[0.6])
    狭间暗域_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    秘闻副本_检测在战斗场景 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(191, 671, 517, 48), threshold=[0.8])
    自动战斗_战斗界面鬼火8 = JTemplateMatch(template=['准备和挑战/战斗界面鬼火8.png'], roi=(519, 674, 93, 44), threshold=[0.8])

LOCATORS = BattleUI.locators()

LEGACY = {('LBS现世', '检测在战斗场景'): 'LBS现世_检测在战斗场景',
 ('个人突破', '检测在战斗场景'): '个人突破_检测在战斗场景',
 ('个人突破', '血条'): '血条',
 ('准备', '检测在战斗场景'): '准备_检测在战斗场景',
 ('副本组队', '战斗内快捷功能'): '战斗内快捷功能',
 ('副本组队', '战斗已停止'): '副本组队_战斗已停止',
 ('副本组队', '检测在战斗场景'): '副本组队_检测在战斗场景',
 ('加成管理', '局内加成'): '局内加成',
 ('寮突', '检测在战斗场景'): '寮突_检测在战斗场景',
 ('探索', '战斗界面鬼火8'): '探索_战斗界面鬼火8',
 ('斗技', '检测在战斗场景'): '斗技_检测在战斗场景',
 ('活动', '检测在战斗场景'): '活动_检测在战斗场景',
 ('测试', '检测在战斗场景'): '测试_检测在战斗场景',
 ('清理御魂', '战斗已停止'): '清理御魂_战斗已停止',
 ('狭间暗域', '检测在战斗场景'): '狭间暗域_检测在战斗场景',
 ('秘闻副本', '检测在战斗场景'): '秘闻副本_检测在战斗场景',
 ('自动战斗', '战斗界面鬼火8'): '自动战斗_战斗界面鬼火8'}

CLICK_AREAS = {'LBS现世_检测在战斗场景': (603, 564, 39, 59),
 '战斗内快捷功能': (303, 22, 26, 26),
 '测试_检测在战斗场景': (603, 564, 39, 59),
 '自动战斗_战斗界面鬼火8': (31, 637, 63, 49)}

METADATA = {'LBS现世_检测在战斗场景': {'clickRegion': [603, 564, 642, 623],
                   'region': [191, 671, 708, 719],
                   'template': './img/准备和挑战/战斗界面鬼火8.bmp',
                   'threshold': 0.8},
 '个人突破_检测在战斗场景': {'region': [191, 671, 708, 719], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.8},
 '准备_检测在战斗场景': {'region': [191, 671, 708, 719], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.8},
 '副本组队_战斗已停止': {'region': [1, 529, 175, 611], 'template': './img/副本/副本组队/战斗已停止.bmp', 'threshold': 0.6},
 '副本组队_检测在战斗场景': {'region': [191, 671, 708, 719], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.8},
 '寮突_检测在战斗场景': {'region': [191, 671, 708, 719], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.6},
 '局内加成': {'disableGesture': True,
          'region': [1002, 35, 1190, 161],
          'silent': True,
          'template': './img/副本/加成管理/局内加成.bmp',
          'threshold': 0.7},
 '战斗内快捷功能': {'clickRegion': [303, 22, 329, 48],
             'region': [191, 671, 708, 719],
             'template': './img/准备和挑战/战斗界面鬼火8.bmp',
             'threshold': 0.8},
 '探索_战斗界面鬼火8': {'region': [191, 671, 708, 719], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.8},
 '斗技_检测在战斗场景': {'region': [215, 678, 307, 716], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.8},
 '活动_检测在战斗场景': {'region': [222, 676, 307, 717], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.8},
 '测试_检测在战斗场景': {'clickRegion': [603, 564, 642, 623],
                'region': [191, 671, 708, 719],
                'template': './img/准备和挑战/战斗界面鬼火8.bmp',
                'threshold': 0.8},
 '清理御魂_战斗已停止': {'region': [1, 529, 175, 611], 'template': './img/奉纳御魂/战斗已停止.bmp', 'threshold': 0.6},
 '狭间暗域_检测在战斗场景': {'region': [191, 671, 708, 719], 'template': './img/准备和挑战/战斗界面鬼火8.bmp', 'threshold': 0.8},
 '秘闻副本_检测在战斗场景': {'region': [191, 671, 708, 719],
                  'silent': True,
                  'template': './img/准备和挑战/战斗界面鬼火8.bmp',
                  'threshold': 0.8},
 '自动战斗_战斗界面鬼火8': {'clickRegion': [31, 637, 94, 686],
                  'region': [519, 674, 612, 718],
                  'template': './img/准备和挑战/战斗界面鬼火8.bmp',
                  'threshold': 0.8},
 '血条': {'macMax': 24, 'region': [6, 264, 1274, 490], 'template': './img/准备和挑战/血条.bmp', 'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


from copy import deepcopy

FIXTURES += ('tests/fixtures/live/exploration_combat/expected.json',)

_bar = deepcopy(BattleUI.血条)
_bar.roi = (0, 0, 1280, 490)
BloodUI = type('BloodUI', (UI,), {'bars': _bar})
LOCATORS['target_bars'] = BloodUI.bars
