"""灵染试炼挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'spirit_dye_challenge'
SCREEN_NAME = '灵染试炼挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()

class SpiritDyeChallengeUI(UI):
    灵染试炼 = JTemplateMatch(template=['准备和挑战/灵染试炼.png'], roi=(1000, 500, 280, 220), threshold=[0.8])

LOCATORS = SpiritDyeChallengeUI.locators()

LEGACY = {('单人挑战', '灵染试炼'): '灵染试炼'}
