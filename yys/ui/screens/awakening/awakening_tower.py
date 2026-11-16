"""觉醒之塔麒麟选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'awakening_tower'
SCREEN_NAME = '觉醒之塔麒麟选择页'
SCENARIO = 'awakening'
SCENARIO_NAME = '觉醒副本'
FIXTURES = ('tests/fixtures/live/awakening_tower/expected.json',)


class AwakeningTowerUI(UI):
    觉醒之塔 = JTemplateMatch(template=['副本/觉醒副本/觉醒之塔.png'], roi=(125, 0, 265, 90), threshold=[0.8])
    选择火麒麟 = JTemplateMatch(template=['副本/觉醒副本/觉醒之塔.png'], roi=(125, 0, 265, 90), threshold=[0.8])
    选择风麒麟 = JTemplateMatch(template=['副本/觉醒副本/觉醒之塔.png'], roi=(125, 0, 265, 90), threshold=[0.8])
    选择水麒麟 = JTemplateMatch(template=['副本/觉醒副本/觉醒之塔.png'], roi=(125, 0, 265, 90), threshold=[0.8])
    选择雷麒麟 = JTemplateMatch(template=['副本/觉醒副本/觉醒之塔.png'], roi=(125, 0, 265, 90), threshold=[0.8])

LOCATORS = AwakeningTowerUI.locators()

LEGACY = {('觉醒副本', '觉醒之塔'): '觉醒之塔',
 ('觉醒副本', '选择水麒麟'): '选择水麒麟',
 ('觉醒副本', '选择火麒麟'): '选择火麒麟',
 ('觉醒副本', '选择雷麒麟'): '选择雷麒麟',
 ('觉醒副本', '选择风麒麟'): '选择风麒麟'}

CLICK_AREAS = {'选择水麒麟': (735, 225, 199, 315),
 '选择火麒麟': (131, 255, 199, 270),
 '选择雷麒麟': (1031, 232, 207, 212),
 '选择风麒麟': (448, 216, 169, 246)}

METADATA = {'觉醒之塔': {'region': [125, 0, 390, 90], 'template': './img/副本/觉醒副本/觉醒之塔.bmp', 'threshold': 0.8},
 '选择水麒麟': {'clickRegion': [735, 225, 934, 540],
           'disableGesture': True,
           'region': [125, 0, 390, 90],
           'template': './img/副本/觉醒副本/觉醒之塔.bmp',
           'threshold': 0.8},
 '选择火麒麟': {'clickRegion': [131, 255, 330, 525],
           'disableGesture': True,
           'region': [125, 0, 390, 90],
           'template': './img/副本/觉醒副本/觉醒之塔.bmp',
           'threshold': 0.8},
 '选择雷麒麟': {'clickRegion': [1031, 232, 1238, 444],
           'disableGesture': True,
           'region': [125, 0, 390, 90],
           'template': './img/副本/觉醒副本/觉醒之塔.bmp',
           'threshold': 0.8},
 '选择风麒麟': {'clickRegion': [448, 216, 617, 462],
           'disableGesture': True,
           'region': [125, 0, 390, 90],
           'template': './img/副本/觉醒副本/觉醒之塔.bmp',
           'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
