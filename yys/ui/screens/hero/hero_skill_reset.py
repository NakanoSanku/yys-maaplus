"""英杰技能重置确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_skill_reset'
SCREEN_NAME = '英杰技能重置确认弹窗'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ()

class HeroSkillResetUI(UI):
    确认重置 = JTemplateMatch(template=['副本/英杰试炼/技能本/确认重置.png'], roi=(399, 331, 486, 200), threshold=[0.8])

LOCATORS = HeroSkillResetUI.locators()

LEGACY = {('英杰技能本', '确认重置'): '确认重置'}
