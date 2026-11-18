"""结界自动邀请编辑页。读取已选数量时不改名单。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'barrier_invite_edit'
SCREEN_NAME = '结界自动邀请人数'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/barrier_cards/expected.json',)


class BarrierInviteEditUI(UI):
    人数标题 = JTemplateMatch(template=['live/own_barrier_invite_count_label.png'], roi=(654, 99, 219, 49), threshold=[0.94])
    人数 = JOCR(roi=(862, 104, 67, 34), expected=[r'^\d{1,2}\s*/\s*30$'])
    完成 = JTemplateMatch(template=['live/own_barrier_invite_edit_done.png'], roi=(559, 529, 164, 76), threshold=[0.94])


LOCATORS = BarrierInviteEditUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
