"""默认邀请确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_auto_invite_dialog'
SCREEN_NAME = '默认邀请确认弹窗'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()

class TeamAutoInviteDialogUI(UI):
    默认邀请 = JTemplateMatch(template=['副本/副本组队/默认邀请.png'], roi=(580, 336, 163, 47), threshold=[0.8])
    不再提醒 = JTemplateMatch(template=['公用/通用不再提醒未勾选.png'], roi=(503, 334, 121, 58), threshold=[0.8])
    guards_默认邀请 = JTemplateMatch(template=['公用/默认邀请.png'], roi=(580, 336, 163, 47), threshold=[0.8])

LOCATORS = TeamAutoInviteDialogUI.locators()

LEGACY = {('副本组队', '不再提醒'): '不再提醒', ('副本组队', '默认邀请'): '默认邀请', ('结算', 'guards/默认邀请'): 'guards_默认邀请'}
