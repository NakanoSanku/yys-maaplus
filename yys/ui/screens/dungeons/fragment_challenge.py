"""式神碎片挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'fragment_challenge'
SCREEN_NAME = '式神碎片挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()


class FragmentChallengeUI(UI):
    式神碎片挑战 = JTemplateMatch(template=['准备和挑战/式神碎片挑战.png'], roi=(1022, 516, 234, 202), threshold=[0.85])

LOCATORS = FragmentChallengeUI.locators()

LEGACY = {('悬赏封印', '式神碎片挑战'): '式神碎片挑战'}

CLICK_AREAS = {}

METADATA = {'式神碎片挑战': {'region': [1022, 516, 1256, 718], 'template': './img/准备和挑战/式神碎片挑战.bmp', 'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
