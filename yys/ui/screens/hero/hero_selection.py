"""英杰试炼选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_selection'
SCREEN_NAME = '英杰试炼选择页'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ('tests/fixtures/live/hero/expected.json',)


class HeroSelectionUI(UI):
    英杰技能本_退出 = JTemplateMatch(template=['副本/英杰试炼/退出.png'], roi=(5, 5, 83, 74), threshold=[0.8])
    英杰技能本_鬼兵演武副本 = JTemplateMatch(template=['副本/英杰试炼/经验本/鬼兵演武副本.png'], roi=(12, 609, 144, 103), threshold=[0.8])
    英杰技能本_传承试炼副本 = JTemplateMatch(template=['副本/英杰试炼/经验本/传承试炼副本.png'], roi=(24, 610, 117, 94), threshold=[0.8])
    英杰经验本_退出 = JTemplateMatch(template=['副本/英杰试炼/退出.png'], roi=(5, 5, 83, 74), threshold=[0.8])
    英杰经验本_鬼兵演武副本 = JTemplateMatch(template=['副本/英杰试炼/经验本/鬼兵演武副本.png'], roi=(12, 609, 144, 103), threshold=[0.8])
    英杰经验本_传承试炼副本 = JTemplateMatch(template=['副本/英杰试炼/经验本/传承试炼副本.png'], roi=(24, 610, 117, 94), threshold=[0.8])

LOCATORS = HeroSelectionUI.locators()

LEGACY = {('英杰技能本', '传承试炼副本'): '英杰技能本_传承试炼副本',
 ('英杰技能本', '退出'): '英杰技能本_退出',
 ('英杰技能本', '鬼兵演武副本'): '英杰技能本_鬼兵演武副本',
 ('英杰经验本', '传承试炼副本'): '英杰经验本_传承试炼副本',
 ('英杰经验本', '退出'): '英杰经验本_退出',
 ('英杰经验本', '鬼兵演武副本'): '英杰经验本_鬼兵演武副本'}

CLICK_AREAS = {'英杰技能本_传承试炼副本': (1081, 404, 73, 90),
 '英杰技能本_鬼兵演武副本': (1089, 404, 79, 85),
 '英杰经验本_传承试炼副本': (309, 326, 74, 84),
 '英杰经验本_鬼兵演武副本': (98, 404, 78, 68)}

METADATA = {'英杰技能本_传承试炼副本': {'clickRegion': [1081, 404, 1154, 494],
                  'disableGesture': True,
                  'region': [24, 610, 141, 704],
                  'template': './img/副本/英杰试炼/经验本/传承试炼副本.bmp',
                  'threshold': 0.8},
 '英杰技能本_退出': {'region': [5, 5, 88, 79], 'template': './img/副本/英杰试炼/退出.bmp', 'threshold': 0.8},
 '英杰技能本_鬼兵演武副本': {'clickRegion': [1089, 404, 1168, 489],
                  'disableGesture': True,
                  'region': [12, 609, 156, 712],
                  'template': './img/副本/英杰试炼/经验本/鬼兵演武副本.bmp',
                  'threshold': 0.8},
 '英杰经验本_传承试炼副本': {'clickRegion': [309, 326, 383, 410],
                  'disableGesture': True,
                  'region': [24, 610, 141, 704],
                  'template': './img/副本/英杰试炼/经验本/传承试炼副本.bmp',
                  'threshold': 0.8},
 '英杰经验本_退出': {'region': [5, 5, 88, 79], 'template': './img/副本/英杰试炼/退出.bmp', 'threshold': 0.8},
 '英杰经验本_鬼兵演武副本': {'clickRegion': [98, 404, 176, 472],
                  'disableGesture': True,
                  'region': [12, 609, 156, 712],
                  'template': './img/副本/英杰试炼/经验本/鬼兵演武副本.bmp',
                  'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
