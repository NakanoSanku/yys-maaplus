"""彼世逢魔挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'higan_challenge'
SCREEN_NAME = '彼世逢魔挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()


class HiganChallengeUI(UI):
    挑战_彼世 = JTemplateMatch(template=['准备和挑战/挑战_彼世.png'], roi=(889, 544, 382, 168), threshold=[0.8])
    解锁_彼世逢魔 = JTemplateMatch(template=['准备和挑战/解锁_彼世逢魔.png'], roi=(642, 637, 91, 80), threshold=[0.8])
    上锁_彼世逢魔 = JTemplateMatch(template=['准备和挑战/上锁_彼世逢魔.png'], roi=(642, 637, 91, 80), threshold=[0.8])

LOCATORS = HiganChallengeUI.locators()

LEGACY = {('单人挑战', '上锁_彼世逢魔'): '上锁_彼世逢魔', ('单人挑战', '挑战_彼世'): '挑战_彼世', ('单人挑战', '解锁_彼世逢魔'): '解锁_彼世逢魔'}

CLICK_AREAS = {}

METADATA = {'上锁_彼世逢魔': {'region': [642, 637, 733, 717], 'template': './img/准备和挑战/上锁_彼世逢魔.bmp', 'threshold': 0.8},
 '挑战_彼世': {'region': [889, 544, 1271, 712], 'template': './img/准备和挑战/挑战_彼世.bmp', 'threshold': 0.8},
 '解锁_彼世逢魔': {'region': [642, 637, 733, 717], 'template': './img/准备和挑战/解锁_彼世逢魔.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
