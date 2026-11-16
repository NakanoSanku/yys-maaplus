"""式神挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'式神挑战': {'region': [860, 482, 1031, 590], 'template': './img/准备和挑战/式神挑战.bmp', 'threshold': 0.8},
 '式神挑战上锁': {'region': [609, 516, 698, 567], 'template': './img/准备和挑战/式神挑战上锁.bmp', 'threshold': 0.8},
 '式神挑战解锁': {'region': [609, 516, 698, 567], 'template': './img/准备和挑战/式神挑战解锁.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
