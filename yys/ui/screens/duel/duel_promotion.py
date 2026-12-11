"""斗技晋升提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'duel_promotion'
SCREEN_NAME = '斗技晋升提示'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()

class DuelPromotionUI(UI):
    恭喜晋升 = JTemplateMatch(template=['斗技/恭喜晋升.png'], roi=(460, 10, 365, 122), threshold=[0.8])
    红叉 = JTemplateMatch(template=['斗技/红叉.png'], roi=(1162, 9, 86, 105), threshold=[0.8])

LOCATORS = DuelPromotionUI.locators()

LEGACY = {('斗技', '恭喜晋升'): '恭喜晋升', ('斗技', '红叉'): '红叉'}
