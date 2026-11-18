"""自己的结界卡自动邀请列表。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'barrier_invites'
SCREEN_NAME = '结界自动邀请'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class BarrierInvitesUI(UI):
    标题 = JTemplateMatch(template=['live/own_barrier_invite_title.png'], roi=(567, 82, 158, 63), threshold=[0.94])
    关闭 = JTemplateMatch(template=['live/own_barrier_invite_close.png'], roi=(919, 47, 73, 65), threshold=[0.88])
    编辑 = JTemplateMatch(template=['live/own_barrier_invite_edit.png'], roi=(684, 532, 179, 82), threshold=[0.92])


LOCATORS = BarrierInvitesUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
