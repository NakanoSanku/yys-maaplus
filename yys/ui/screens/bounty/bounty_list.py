"""悬赏封印任务列表。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bounty_list'
SCREEN_NAME = '悬赏封印任务列表'
SCENARIO = 'bounty'
SCENARIO_NAME = '悬赏封印'
FIXTURES = ('tests/fixtures/live/bounty/expected.json',)

class BountyListUI(UI):
    悬赏封印界面 = JCustomRecognition(roi=(557, 36, 196, 77), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['悬赏/悬赏封印界面.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    悬赏领取 = JTemplateMatch(template=['悬赏/悬赏领取.png'], roi=(118, 353, 1043, 120), threshold=[0.8])
    线索 = JTemplateMatch(template=['悬赏/线索.png'], roi=(738, 329, 140, 91), threshold=[0.8])
    悬赏_自己进度已满 = JCustomRecognition(roi=(94, 438, 1116, 69), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['悬赏/悬赏进度满.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    勾协图色 = JCustomRecognition(roi=(121, 521, 1041, 79), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#b17e6f', 'points': [[6, 5, '#c01414'], [25, 11, '#ef3615'], [4, 2, '#b8140c'], [4, 13, '#d4b498'], [14, 9, '#eb371f'], [0, 8, '#7b6249'], [23, 16, '#ed300e'], [14, 0, '#9a1914'], [8, 15, '#c6a88a'], [17, 3, '#ca1c0d'], [24, 6, '#f75730']], 'tolerance': 30, 'macMax': 4, 'maskWidth': 60, 'maskHeight': 60, 'estimateWidth': 29, 'estimateHeight': 13})

LOCATORS = BountyListUI.locators()

LEGACY = {('悬赏封印', '勾协图色'): '勾协图色',
 ('悬赏封印', '悬赏_自己进度已满'): '悬赏_自己进度已满',
 ('悬赏封印', '悬赏封印界面'): '悬赏封印界面',
 ('悬赏封印', '悬赏领取'): '悬赏领取',
 ('悬赏封印', '线索'): '线索'}

CLICK_AREAS = {'悬赏封印界面': (1188, 88, 42, 42), '线索': (1184, 112, 34, 34)}

DATA = {('悬赏封印', '勾玉奖励完整卡片X范围'): [100, 1180], ('悬赏封印', '悬赏卡片横向滑动区域'): [242, 216, 998, 334]}

# BEGIN SCREEN CUSTOMIZATIONS

class BountyProgressUI(UI):
    体力悬赏 = JOCR(roi=(121, 513, 1041, 89), expected=['^体力(?:[×x]?[0-9]+)?$'], threshold=0.83)
    卡片邀请 = JOCR(roi=(120, 337, 1035, 185), expected=['^(?:邀请|邀请好友)$'], threshold=0.84)
    卡片已邀请 = JOCR(roi=(120, 337, 1035, 185), expected=['^已邀请$'], threshold=0.85)
    邀请列表 = JOCR(roi=(350, 42, 580, 152), expected=['^(?:邀请好友|邀请好友协作|选择协作好友)$'], threshold=0.85)
    好友行 = JOCR(roi=(245, 178, 760, 380), threshold=0.84)
    已邀请 = JOCR(roi=(245, 158, 760, 405), expected=['已邀请', '邀请成功'], threshold=0.82)
    邀请返回 = JOCR(roi=(360, 516, 565, 153), expected=['^(?:返回|关闭|完成)$'], threshold=0.83)
    委托进度 = JOCR(roi=(128, 444, 1045, 80), expected=[r'^[0-9]+\s*/\s*[0-9]+$'], threshold=0.7)

LOCATORS.update(BountyProgressUI.locators())
