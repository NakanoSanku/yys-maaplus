"""觉醒之塔麒麟选择页。"""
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
