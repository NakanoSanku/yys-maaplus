"""式神挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'shikigami_challenge'
SCREEN_NAME = '式神挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()

class ShikigamiChallengeUI(UI):
    式神挑战 = JTemplateMatch(template=['准备和挑战/式神挑战.png'], roi=(860, 482, 171, 108), threshold=[0.8])
    式神挑战解锁 = JTemplateMatch(template=['准备和挑战/式神挑战解锁.png'], roi=(609, 516, 89, 51), threshold=[0.8])
    式神挑战上锁 = JTemplateMatch(template=['准备和挑战/式神挑战上锁.png'], roi=(609, 516, 89, 51), threshold=[0.8])

LOCATORS = ShikigamiChallengeUI.locators()

LEGACY = {('单人挑战', '式神挑战'): '式神挑战', ('单人挑战', '式神挑战上锁'): '式神挑战上锁', ('单人挑战', '式神挑战解锁'): '式神挑战解锁'}
