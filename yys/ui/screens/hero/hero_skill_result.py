"""梦虚秘境结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_skill_result'
SCREEN_NAME = '梦虚秘境结算页'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ()


class HeroSkillResultUI(UI):
    imageTemplates_梦虚秘境结算 = JTemplateMatch(template=['结算/梦虚秘境结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_梦虚秘境结算 = JTemplateMatch(template=['结算/梦虚秘境结算.png'], roi=(246, 387, 784, 146), threshold=[0.85])

LOCATORS = HeroSkillResultUI.locators()

LEGACY = {('结算', 'imageTemplates/梦虚秘境结算'): 'imageTemplates_梦虚秘境结算', ('结算', 'settlements/梦虚秘境结算'): 'settlements_梦虚秘境结算'}

CLICK_AREAS = {}

METADATA = {'imageTemplates_梦虚秘境结算': {'template': './img/结算/梦虚秘境结算.bmp'},
 'settlements_梦虚秘境结算': {'region': [246, 387, 1030, 533],
                        'template': './img/结算/梦虚秘境结算.bmp',
                        'threshold': 0.85}}

SETTLEMENTS = {'settlements_梦虚秘境结算': {'areas': [(1110, 142, 156, 332), (434, 570, 410, 141)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
