"""英杰挑战门票不足提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_ticket_empty'
SCREEN_NAME = '英杰挑战门票不足提示'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ()

class HeroTicketEmptyUI(UI):
    判断无门票 = JTemplateMatch(template=['副本/英杰试炼/技能本/判断无门票.png'], roi=(279, 268, 540, 80), threshold=[0.8])

LOCATORS = HeroTicketEmptyUI.locators()

LEGACY = {('英杰技能本', '判断无门票'): '判断无门票'}
