"""英杰技能重置确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'确认重置': {'region': [399, 331, 885, 531], 'template': './img/副本/英杰试炼/技能本/确认重置.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
