"""悬赏协作邀请弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bounty_invitation'
SCREEN_NAME = '悬赏协作邀请弹窗'
SCENARIO = 'bounty'
SCENARIO_NAME = '悬赏封印'
FIXTURES = ()


class BountyInvitationUI(UI):
    悬赏封印 = JTemplateMatch(template=['悬赏/悬赏封印.png'], roi=(821, 450, 99, 96), threshold=[0.8])
    悬赏封印接受 = JTemplateMatch(template=['悬赏/悬赏封印.png'], roi=(821, 450, 99, 96), threshold=[0.8])
    悬赏封印拒绝 = JTemplateMatch(template=['悬赏/悬赏封印.png'], roi=(821, 450, 99, 96), threshold=[0.8])
    勾协图色 = JCustomRecognition(roi=(646, 491, 101, 94), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#b17e6f', 'points': [[6, 5, '#c01414'], [25, 11, '#ef3615'], [4, 2, '#b8140c'], [4, 13, '#d4b498'], [14, 9, '#eb371f'], [0, 8, '#7b6249'], [23, 16, '#ed300e'], [14, 0, '#9a1914'], [8, 15, '#c6a88a'], [17, 3, '#ca1c0d'], [24, 6, '#f75730']], 'tolerance': 25})
    guards_悬赏封印 = JTemplateMatch(template=['悬赏/悬赏封印.png'], roi=(555, 144, 158, 64), threshold=[0.8])

LOCATORS = BountyInvitationUI.locators()

LEGACY = {('悬赏协作', '勾协图色'): '勾协图色',
 ('悬赏协作', '悬赏封印'): '悬赏封印',
 ('悬赏协作', '悬赏封印拒绝'): '悬赏封印拒绝',
 ('悬赏协作', '悬赏封印接受'): '悬赏封印接受',
 ('结算', 'guards/悬赏封印'): 'guards_悬赏封印'}

CLICK_AREAS = {'悬赏封印拒绝': (787, 79, 28, 30), '悬赏封印接受': (847, 472, 43, 49)}

METADATA = {'guards_悬赏封印': {'region': [555, 144, 713, 208], 'template': './img/悬赏/悬赏封印.bmp', 'threshold': 0.8},
 '勾协图色': {'colorS': [[6, 5, '#c01414'],
                     [25, 11, '#ef3615'],
                     [4, 2, '#b8140c'],
                     [4, 13, '#d4b498'],
                     [14, 9, '#eb371f'],
                     [0, 8, '#7b6249'],
                     [23, 16, '#ed300e'],
                     [14, 0, '#9a1914'],
                     [8, 15, '#c6a88a'],
                     [17, 3, '#ca1c0d'],
                     [24, 6, '#f75730']],
          'firstColor': '#b17e6f',
          'region': [646, 491, 747, 585],
          'template': '勾协图色',
          'threshold': 25},
 '悬赏封印': {'region': [821, 450, 920, 546], 'template': './img/悬赏/悬赏封印.bmp', 'threshold': 0.8},
 '悬赏封印拒绝': {'clickRegion': [787, 79, 815, 109],
            'disableGesture': True,
            'region': [821, 450, 920, 546],
            'template': './img/悬赏/悬赏封印.bmp',
            'threshold': 0.8},
 '悬赏封印接受': {'clickRegion': [847, 472, 890, 521],
            'disableGesture': True,
            'region': [821, 450, 920, 546],
            'template': './img/悬赏/悬赏封印.bmp',
            'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('悬赏协作', '勾协截图区域'): [484, 358, 813, 563]}

# BEGIN SCREEN CUSTOMIZATIONS
