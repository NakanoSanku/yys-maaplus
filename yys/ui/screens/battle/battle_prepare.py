"""战斗准备。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'battle_prepare'
SCREEN_NAME = '战斗准备'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BattlePrepareUI(UI):
    个人突破_配置队伍 = JTemplateMatch(template=['公用/配置队伍.png'], roi=(697, 681, 78, 36), threshold=[0.8])
    准备 = JCustomRecognition(roi=(673, 299, 607, 421), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['准备和挑战/准备.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    准备一 = JCustomRecognition(roi=(673, 299, 607, 421), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['准备和挑战/准备一.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    准备_配置队伍 = JTemplateMatch(template=['公用/配置队伍.png'], roi=(697, 681, 78, 36), threshold=[0.8])
    单人挑战_配置队伍 = JTemplateMatch(template=['公用/配置队伍.png'], roi=(496, 666, 290, 54), threshold=[0.8])
    道馆准备 = JCustomRecognition(roi=(1062, 510, 213, 207), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/道馆/道馆准备.png'], 'thresholds': [0.8], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    探索_配置队伍 = JTemplateMatch(template=['公用/配置队伍.png'], roi=(697, 681, 78, 36), threshold=[0.8])

LOCATORS = BattlePrepareUI.locators()

LEGACY = {('个人突破', '配置队伍'): '个人突破_配置队伍',
 ('准备', '准备'): '准备',
 ('准备', '准备一'): '准备一',
 ('准备', '配置队伍'): '准备_配置队伍',
 ('单人挑战', '配置队伍'): '单人挑战_配置队伍',
 ('寮突', '道馆准备'): '道馆准备',
 ('探索', '配置队伍'): '探索_配置队伍'}

CLICK_AREAS = {'准备': (1121, 541, 110, 127), '准备一': (1121, 541, 110, 127)}

METADATA = {'个人突破_配置队伍': {'region': [697, 681, 775, 717], 'template': './img/公用/配置队伍.bmp', 'threshold': 0.8},
 '准备': {'clickRegion': [1121, 541, 1231, 668],
        'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'disableGesture': True,
        'isColor': True,
        'region': [673, 299, 1280, 720],
        'template': './img/准备和挑战/准备.bmp',
        'threshold': 0.8},
 '准备_配置队伍': {'region': [697, 681, 775, 717], 'template': './img/公用/配置队伍.bmp', 'threshold': 0.8},
 '准备一': {'clickRegion': [1121, 541, 1231, 668],
         'colorMatchRatio': 0.5,
         'colorSampleCount': 9,
         'colorThreshold': 20,
         'disableGesture': True,
         'isColor': True,
         'region': [673, 299, 1280, 720],
         'template': './img/准备和挑战/准备一.bmp',
         'threshold': 0.8},
 '单人挑战_配置队伍': {'region': [496, 666, 786, 720], 'template': './img/公用/配置队伍.bmp', 'threshold': 0.8},
 '探索_配置队伍': {'region': [697, 681, 775, 717], 'template': './img/公用/配置队伍.bmp', 'threshold': 0.8},
 '道馆准备': {'colorThreshold': 5,
          'isColor': True,
          'region': [1062, 510, 1275, 717],
          'skipStuckCheck': True,
          'template': './img/突破/道馆/道馆准备.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class ExplorationFormationUI(UI):
    探索站位蓝圈 = JTemplateMatch(
        template=['live/exploration_formation_ring.png'], roi=(803, 320, 60, 88), threshold=[0.82]
    )


FIXTURES = ('tests/fixtures/live/exploration_combat/expected.json',)
LOCATORS.update(ExplorationFormationUI.locators())
