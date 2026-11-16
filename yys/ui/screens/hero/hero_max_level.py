"""英杰等级已满提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_max_level'
SCREEN_NAME = '英杰等级已满提示'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ()


class HeroMaxLevelUI(UI):
    御灵等级满 = JTemplateMatch(template=['副本/英杰试炼/经验本/御灵等级满.png'], roi=(96, 451, 230, 99), threshold=[0.8])
    等级已满 = JTemplateMatch(template=['副本/英杰试炼/经验本/等级已满.png'], roi=(418, 248, 445, 139), threshold=[0.8])

LOCATORS = HeroMaxLevelUI.locators()

LEGACY = {('英杰经验本', '御灵等级满'): '御灵等级满', ('英杰经验本', '等级已满'): '等级已满'}

CLICK_AREAS = {}

METADATA = {'御灵等级满': {'region': [96, 451, 326, 550], 'template': './img/副本/英杰试炼/经验本/御灵等级满.bmp', 'threshold': 0.8},
 '等级已满': {'region': [418, 248, 863, 387], 'template': './img/副本/英杰试炼/经验本/等级已满.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
