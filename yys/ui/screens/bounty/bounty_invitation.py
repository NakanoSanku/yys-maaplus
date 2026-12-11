"""悬赏协作邀请弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bounty_invitation'
SCREEN_NAME = '悬赏协作邀请弹窗'
SCENARIO = 'bounty'
SCENARIO_NAME = '悬赏封印'
FIXTURES = ()

class BountyInvitationUI(UI):
    悬赏封印 = JTemplateMatch(template=['悬赏/悬赏封印.png'], roi=(821, 450, 99, 96), threshold=[0.8])
    悬赏封印接受 = 悬赏封印
    悬赏封印拒绝 = 悬赏封印
    勾协图色 = JCustomRecognition(roi=(646, 491, 101, 94), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#b17e6f', 'points': [[6, 5, '#c01414'], [25, 11, '#ef3615'], [4, 2, '#b8140c'], [4, 13, '#d4b498'], [14, 9, '#eb371f'], [0, 8, '#7b6249'], [23, 16, '#ed300e'], [14, 0, '#9a1914'], [8, 15, '#c6a88a'], [17, 3, '#ca1c0d'], [24, 6, '#f75730']], 'tolerance': 25})
    guards_悬赏封印 = JTemplateMatch(template=['悬赏/悬赏封印.png'], roi=(555, 144, 158, 64), threshold=[0.8])

LOCATORS = BountyInvitationUI.locators()

LEGACY = {('悬赏协作', '勾协图色'): '勾协图色',
 ('悬赏协作', '悬赏封印'): '悬赏封印',
 ('悬赏协作', '悬赏封印拒绝'): '悬赏封印拒绝',
 ('悬赏协作', '悬赏封印接受'): '悬赏封印接受',
 ('结算', 'guards/悬赏封印'): 'guards_悬赏封印'}

CLICK_AREAS = {'悬赏封印拒绝': (787, 79, 28, 30), '悬赏封印接受': (847, 472, 43, 49)}

DATA = {('悬赏协作', '勾协截图区域'): [484, 358, 813, 563]}

# BEGIN SCREEN CUSTOMIZATIONS

class BountyInvitationDetailsUI(UI):
    体力 = JOCR(roi=(597, 406, 188, 168), expected=[r'^体力(?:\s*[×x]?\s*[0-9]+)?$'], threshold=0.84)
    邀请来源 = JOCR(roi=(430, 200, 545, 255), expected=['邀请', '协作好友'], threshold=0.85)

LOCATORS.update(BountyInvitationDetailsUI.locators())
