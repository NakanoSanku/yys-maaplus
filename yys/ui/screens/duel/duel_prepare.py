"""斗技式神准备页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'duel_prepare'
SCREEN_NAME = '斗技式神准备页'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()

class DuelPrepareUI(UI):
    斗技自动上阵 = JTemplateMatch(template=['斗技/自动上阵.png'], roi=(5, 56, 167, 209), threshold=[0.7])

LOCATORS = DuelPrepareUI.locators()

LEGACY = {('斗技', '斗技自动上阵'): '斗技自动上阵'}
