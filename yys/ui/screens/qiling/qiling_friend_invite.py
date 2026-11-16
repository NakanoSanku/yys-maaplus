"""契灵邀请好友页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_friend_invite'
SCREEN_NAME = '契灵邀请好友页'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ()


class QilingFriendInviteUI(UI):
    好友 = JTemplateMatch(template=['副本/契灵/邀请.png'], roi=(695, 532, 161, 91), threshold=[0.8])
    跨区 = JTemplateMatch(template=['副本/契灵/邀请.png'], roi=(695, 532, 161, 91), threshold=[0.8])
    最近组队 = JTemplateMatch(template=['副本/契灵/最近组队.png'], roi=(344, 146, 583, 389), threshold=[0.8])
    邀请 = JTemplateMatch(template=['副本/契灵/邀请.png'], roi=(695, 532, 161, 91), threshold=[0.8])

LOCATORS = QilingFriendInviteUI.locators()

LEGACY = {('契灵', '好友'): '好友', ('契灵', '最近组队'): '最近组队', ('契灵', '跨区'): '跨区', ('契灵', '邀请'): '邀请'}

CLICK_AREAS = {'好友': (365, 88, 83, 50), '最近组队': (539, 185, 87, 79), '跨区': (476, 91, 93, 45)}

METADATA = {'好友': {'clickRegion': [365, 88, 448, 138],
        'region': [695, 532, 856, 623],
        'template': './img/副本/契灵/邀请.bmp',
        'threshold': 0.8},
 '最近组队': {'clickRegion': [539, 185, 626, 264],
          'region': [344, 146, 927, 535],
          'template': './img/副本/契灵/最近组队.bmp',
          'threshold': 0.8},
 '跨区': {'clickRegion': [476, 91, 569, 136],
        'region': [695, 532, 856, 623],
        'template': './img/副本/契灵/邀请.bmp',
        'threshold': 0.8},
 '邀请': {'region': [695, 532, 856, 623], 'template': './img/副本/契灵/邀请.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
