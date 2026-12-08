"""幻境挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'illusion_challenge'
SCREEN_NAME = '幻境挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()

class IllusionChallengeUI(UI):
    幻境挑战 = JTemplateMatch(template=['准备和挑战/幻境挑战.png'], roi=(984, 475, 288, 239), threshold=[0.8])
    幻境上锁 = JTemplateMatch(template=['准备和挑战/幻境上锁.png'], roi=(708, 592, 144, 101), threshold=[0.8])
    幻境解锁 = JTemplateMatch(template=['准备和挑战/幻境解锁.png'], roi=(708, 592, 144, 101), threshold=[0.8])

LOCATORS = IllusionChallengeUI.locators()

LEGACY = {('单人挑战', '幻境上锁'): '幻境上锁', ('单人挑战', '幻境挑战'): '幻境挑战', ('单人挑战', '幻境解锁'): '幻境解锁'}
