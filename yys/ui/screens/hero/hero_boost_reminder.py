"""英杰经验加成提醒弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_boost_reminder'
SCREEN_NAME = '英杰经验加成提醒弹窗'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ()


class HeroBoostReminderUI(UI):
    开始挑战 = JTemplateMatch(template=['副本/英杰试炼/经验本/开始挑战.png'], roi=(615, 376, 247, 130), threshold=[0.8])
    未勾选 = JTemplateMatch(template=['公用/通用不再提醒未勾选.png'], roi=(503, 334, 121, 58), threshold=[0.8])
    已勾选 = JTemplateMatch(template=['公用/通用不再提醒已勾选.png'], roi=(503, 334, 121, 58), threshold=[0.8])

LOCATORS = HeroBoostReminderUI.locators()

LEGACY = {('英杰经验本', '已勾选'): '已勾选', ('英杰经验本', '开始挑战'): '开始挑战', ('英杰经验本', '未勾选'): '未勾选'}

CLICK_AREAS = {}

METADATA = {'已勾选': {'region': [503, 334, 624, 392], 'template': './img/公用/通用不再提醒已勾选.bmp', 'threshold': 0.8},
 '开始挑战': {'region': [615, 376, 862, 506], 'template': './img/副本/英杰试炼/经验本/开始挑战.bmp', 'threshold': 0.8},
 '未勾选': {'region': [503, 334, 624, 392], 'template': './img/公用/通用不再提醒未勾选.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
