"""秘闻副本挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'secret_challenge'
SCREEN_NAME = '秘闻副本挑战页'
SCENARIO = 'secret'
SCENARIO_NAME = '秘闻副本'
FIXTURES = ('tests/fixtures/live/secret/expected.json', 'tests/fixtures/live/secret_preset/expected.json')


class SecretChallengeUI(UI):
    秘闻解锁 = JTemplateMatch(template=['副本/秘闻副本/秘闻解锁.png'], roi=(1093, 665, 84, 50), threshold=[0.8])
    秘闻上锁 = JTemplateMatch(template=['副本/秘闻副本/秘闻上锁.png'], roi=(1093, 665, 84, 50), threshold=[0.8])
    挑战 = JTemplateMatch(template=['副本/秘闻副本/秘闻上锁.png'], roi=(1093, 665, 84, 50), threshold=[0.8])
    秘闻挑战 = JTemplateMatch(template=['准备和挑战/秘闻挑战.png'], roi=(992, 506, 231, 205), threshold=[0.85])
    体力挑战 = JTemplateMatch(template=['副本/秘闻副本/秘闻挑战体力.png'], roi=(1090, 540, 144, 115), threshold=[0.88])
    秘闻式神录 = JTemplateMatch(template=['公用/式神录.png'], roi=(1169, 424, 108, 102), threshold=[0.79])
    秘闻界面关闭 = JTemplateMatch(template=['准备和挑战/秘闻挑战.png'], roi=(992, 506, 231, 205), threshold=[0.85])
    一键返回 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(15, 3, 242, 90), threshold=[0.7])
    返回一 = JTemplateMatch(template=['副本/秘闻副本/返回_一.png'], roi=(0, 0, 160, 120), threshold=[0.8])
    返回二 = JTemplateMatch(template=['副本/秘闻副本/返回_二.png'], roi=(0, 0, 160, 120), threshold=[0.8])

LOCATORS = SecretChallengeUI.locators()

LEGACY = {('秘闻副本', '一键返回'): '一键返回',
 ('秘闻副本', '挑战'): '挑战',
 ('秘闻副本', '秘闻上锁'): '秘闻上锁',
 ('秘闻副本', '秘闻挑战'): '秘闻挑战',
 ('秘闻副本', '秘闻界面关闭'): '秘闻界面关闭',
 ('秘闻副本', '秘闻解锁'): '秘闻解锁',
 ('秘闻副本', '返回一'): '返回一',
 ('秘闻副本', '返回二'): '返回二'}

CLICK_AREAS = {'挑战': (1114, 558, 90, 88), '秘闻界面关闭': (1157, 100, 41, 36)}

METADATA = {'一键返回': {'disableGesture': True,
          'region': [15, 3, 257, 93],
          'template': './img/公用/返回庭院.bmp',
          'threshold': 0.7},
 '挑战': {'clickRegion': [1114, 558, 1204, 646],
        'disableGesture': True,
        'region': [1093, 665, 1177, 715],
        'template': './img/副本/秘闻副本/秘闻上锁.bmp',
        'threshold': 0.8},
 '秘闻上锁': {'region': [1093, 665, 1177, 715],
          'silent': True,
          'template': './img/副本/秘闻副本/秘闻上锁.bmp',
          'threshold': 0.8},
 '秘闻挑战': {'disableGesture': True,
          'region': [992, 506, 1223, 711],
          'template': './img/准备和挑战/秘闻挑战.bmp',
          'threshold': 0.85},
 '秘闻界面关闭': {'clickRegion': [1157, 100, 1198, 136],
            'disableGesture': True,
            'region': [992, 506, 1223, 711],
            'template': './img/准备和挑战/秘闻挑战.bmp',
            'threshold': 0.85},
 '秘闻解锁': {'disableGesture': True,
          'region': [1093, 665, 1177, 715],
          'template': './img/副本/秘闻副本/秘闻解锁.bmp',
          'threshold': 0.8},
 '返回一': {'disableGesture': True,
         'region': [0, 0, 160, 120],
         'template': './img/副本/秘闻副本/返回_一.bmp',
         'threshold': 0.8},
 '返回二': {'disableGesture': True,
         'region': [0, 0, 160, 120],
         'template': './img/副本/秘闻副本/返回_二.bmp',
         'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
