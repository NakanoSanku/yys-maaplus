"""本次伤害结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'damage_result'
SCREEN_NAME = '本次伤害结算页'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class DamageResultUI(UI):
    imageTemplates_本次伤害结算 = JTemplateMatch(template=['结算/本次伤害结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_本次伤害结算 = JTemplateMatch(template=['结算/本次伤害结算.png'], roi=(387, 360, 187, 95), threshold=[0.8])

LOCATORS = DamageResultUI.locators()

LEGACY = {('结算', 'imageTemplates/本次伤害结算'): 'imageTemplates_本次伤害结算', ('结算', 'settlements/本次伤害结算'): 'settlements_本次伤害结算'}

CLICK_AREAS = {}

METADATA = {'imageTemplates_本次伤害结算': {'template': './img/结算/本次伤害结算.bmp'},
 'settlements_本次伤害结算': {'region': [387, 360, 574, 455], 'template': './img/结算/本次伤害结算.bmp', 'threshold': 0.8}}

SETTLEMENTS = {'settlements_本次伤害结算': {'areas': [(1026, 203, 218, 287)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
