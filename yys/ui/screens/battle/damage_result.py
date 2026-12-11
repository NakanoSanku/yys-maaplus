"""本次伤害结算页。"""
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

SETTLEMENTS = {'settlements_本次伤害结算': {'areas': [(1026, 203, 218, 287)], 'method': 1}}
