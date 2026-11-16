"""组队邀请好友页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_friend_invite'
SCREEN_NAME = '组队邀请好友页'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class TeamFriendInviteUI(UI):
    组队最近 = JTemplateMatch(template=['副本/副本组队/最近.png'], roi=(437, 69, 121, 86), threshold=[0.8])
    组队邀请 = JTemplateMatch(template=['副本/副本组队/组队邀请.png'], roi=(699, 537, 168, 87), threshold=[0.8])
    组队对勾 = JTemplateMatch(template=['副本/副本组队/组队对勾.png'], roi=(338, 167, 599, 110), threshold=[0.8])

LOCATORS = TeamFriendInviteUI.locators()

LEGACY = {('副本组队', '最近好友位1'): '最近好友位1',
 ('副本组队', '最近好友位2'): '最近好友位2',
 ('副本组队', '组队对勾'): '组队对勾',
 ('副本组队', '组队最近'): '组队最近',
 ('副本组队', '组队邀请'): '组队邀请'}

CLICK_AREAS = {'最近好友位1': (513, 192, 112, 71), '最近好友位2': (797, 194, 118, 65)}

METADATA = {'组队对勾': {'macMax': 4,
          'region': [338, 167, 937, 277],
          'template': './img/副本/副本组队/组队对勾.bmp',
          'threshold': 0.8},
 '组队最近': {'region': [437, 69, 558, 155], 'template': './img/副本/副本组队/最近.bmp', 'threshold': 0.8},
 '组队邀请': {'region': [699, 537, 867, 624], 'template': './img/副本/副本组队/组队邀请.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
