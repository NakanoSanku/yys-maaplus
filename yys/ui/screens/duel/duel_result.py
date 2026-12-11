"""斗技专用结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'duel_result'
SCREEN_NAME = '斗技专用结算页'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()

class DuelResultUI(UI):
    imageTemplates_斗技专用结算 = JTemplateMatch(template=['结算/斗技专用结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_斗技专用结算 = JTemplateMatch(template=['结算/斗技专用结算.png'], roi=(652, 328, 609, 380), threshold=[0.8])

LOCATORS = DuelResultUI.locators()

LEGACY = {('结算', 'imageTemplates/斗技专用结算'): 'imageTemplates_斗技专用结算', ('结算', 'settlements/斗技专用结算'): 'settlements_斗技专用结算'}

SETTLEMENTS = {'settlements_斗技专用结算': {'areas': [(1139, 351, 120, 170)], 'method': 1}}

# BEGIN SCREEN CUSTOMIZATIONS

class DuelOutcomeUI(UI):
    判定 = JOCR(roi=(125, 46, 1050, 565), expected=['^(?:胜利|战斗胜利|失败|战斗失败|败北)$'], threshold=0.84)

LOCATORS.update(DuelOutcomeUI.locators())
