"""组队专用结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_result'
SCREEN_NAME = '组队专用结算页'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()

class TeamResultUI(UI):
    imageTemplates_组队专用结算 = JTemplateMatch(template=['结算/组队专用结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_组队专用结算 = JTemplateMatch(template=['结算/组队专用结算.png'], roi=(33, 23, 119, 685), threshold=[0.8])

LOCATORS = TeamResultUI.locators()

LEGACY = {('结算', 'imageTemplates/组队专用结算'): 'imageTemplates_组队专用结算', ('结算', 'settlements/组队专用结算'): 'settlements_组队专用结算'}

SETTLEMENTS = {'settlements_组队专用结算': {'areas': [(1009, 517, 264, 195), (1149, 395, 113, 300)], 'method': 1}}

# BEGIN SCREEN CUSTOMIZATIONS

class TeamResultLiveUI(UI):
    战败标题 = JTemplateMatch(template=['live/team_defeat_title.png'], roi=(655, 44, 354, 193), threshold=[0.87])

LOCATORS.update(TeamResultLiveUI.locators())
