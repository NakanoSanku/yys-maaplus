"""组队房间。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_room'
SCREEN_NAME = '组队房间'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class TeamRoomUI(UI):
    组队界面 = JTemplateMatch(template=['副本/副本组队/组队界面.png'], roi=(80, 20, 151, 49), threshold=[0.8])
    组队挑战 = JCustomRecognition(roi=(1000, 500, 280, 220), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['准备和挑战/组队挑战.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    组队挑战新版 = JCustomRecognition(roi=(1138, 569, 142, 151), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/副本组队/组队挑战按钮.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    永生之海组队挑战 = JCustomRecognition(roi=(1000, 500, 280, 220), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['准备和挑战/永生之海组队挑战.png'], 'thresholds': [0.9], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    队友等级框 = JCustomRecognition(roi=(481, 87, 521, 76), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e9e1a2', 'points': [[-1, 24, '#bd9c77'], [1, 21, '#5a3821'], [-3, 18, '#2b1e12'], [-4, 20, '#754f2f'], [-2, 1, '#b19068'], [-2, 2, '#70502e'], [-2, 4, '#5f3d1f'], [0, 2, '#5b2f17'], [-2, 19, '#613f21']], 'tolerance': 30, 'macMax': 2, 'maskWidth': 180, 'maskHeight': 40, 'estimateWidth': 25, 'estimateHeight': 25})
    第二队友空位 = JCustomRecognition(roi=(932, 147, 271, 221), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d9c9b9', 'points': [[90, -7, '#cdbeb3'], [45, -46, '#dfd0c1'], [49, 44, '#dbc8b3'], [47, 20, '#ffffe8'], [46, 6, '#fefef8'], [46, -7, '#fefdfd'], [46, -16, '#fefef8'], [28, -3, '#fefefe'], [58, -4, '#fffff5'], [45, -3, '#fffffe']], 'tolerance': 15})
    体力 = JTemplateMatch(template=['副本/副本组队/体力.png'], roi=(821, 9, 61, 49), threshold=[0.8])
    取消组队 = JTemplateMatch(template=['副本/副本组队/取消组队.png'], roi=(291, 524, 230, 136), threshold=[0.8])
    组队解锁 = JTemplateMatch(template=['副本/副本组队/组队解锁.png'], roi=(5, 630, 101, 67), threshold=[0.8])
    组队上锁 = JTemplateMatch(template=['副本/副本组队/组队上锁.png'], roi=(5, 630, 101, 67), threshold=[0.8])
    组队加成 = JTemplateMatch(template=['副本/加成管理/组队加成.png'], roi=(219, 8, 999, 99), threshold=[0.8])

LOCATORS = TeamRoomUI.locators()

LEGACY = {('副本组队', '体力'): '体力',
 ('副本组队', '取消组队'): '取消组队',
 ('副本组队', '永生之海组队挑战'): '永生之海组队挑战',
 ('副本组队', '第二队友空位'): '第二队友空位',
 ('副本组队', '组队上锁'): '组队上锁',
 ('副本组队', '组队挑战'): '组队挑战',
 ('副本组队', '组队挑战新版'): '组队挑战新版',
 ('副本组队', '组队界面'): '组队界面',
 ('副本组队', '组队解锁'): '组队解锁',
 ('副本组队', '队友等级框'): '队友等级框',
 ('加成管理', '组队加成'): '组队加成'}

CLICK_AREAS = {'取消组队': (16, 129, 92, 162)}

METADATA = {'体力': {'region': [821, 9, 882, 58], 'template': './img/副本/副本组队/体力.bmp', 'threshold': 0.8},
 '取消组队': {'clickRegion': [16, 129, 108, 291],
          'region': [291, 524, 521, 660],
          'template': './img/副本/副本组队/取消组队.bmp',
          'threshold': 0.8},
 '永生之海组队挑战': {'colorThreshold': 5,
              'disableGesture': True,
              'isColor': True,
              'region': [1000, 500, 1280, 720],
              'silent': True,
              'template': './img/准备和挑战/永生之海组队挑战.bmp',
              'threshold': 0.9},
 '第二队友空位': {'colorS': [[90, -7, '#cdbeb3'],
                       [45, -46, '#dfd0c1'],
                       [49, 44, '#dbc8b3'],
                       [47, 20, '#ffffe8'],
                       [46, 6, '#fefef8'],
                       [46, -7, '#fefdfd'],
                       [46, -16, '#fefef8'],
                       [28, -3, '#fefefe'],
                       [58, -4, '#fffff5'],
                       [45, -3, '#fffffe']],
            'disableGesture': True,
            'firstColor': '#d9c9b9',
            'region': [932, 147, 1203, 368],
            'silent': True,
            'template': '第二队友空位图色',
            'threshold': 15},
 '组队上锁': {'region': [5, 630, 106, 697],
          'silent': True,
          'template': './img/副本/副本组队/组队上锁.bmp',
          'threshold': 0.8},
 '组队加成': {'disableGesture': True,
          'region': [219, 8, 1218, 107],
          'silent': True,
          'template': './img/副本/加成管理/组队加成.bmp',
          'threshold': 0.8},
 '组队挑战': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [1000, 500, 1280, 720],
          'template': './img/准备和挑战/组队挑战.png',
          'threshold': 0.8},
 '组队挑战新版': {'colorMatchRatio': 0.5,
            'colorSampleCount': 9,
            'colorThreshold': 20,
            'disableGesture': True,
            'isColor': True,
            'region': [1138, 569, 1280, 720],
            'template': './img/副本/副本组队/组队挑战按钮.bmp',
            'threshold': 0.8},
 '组队界面': {'region': [80, 20, 231, 69], 'template': './img/副本/副本组队/组队界面.bmp', 'threshold': 0.8},
 '组队解锁': {'disableGesture': True,
          'region': [5, 630, 106, 697],
          'template': './img/副本/副本组队/组队解锁.bmp',
          'threshold': 0.8},
 '队友等级框': {'colorS': [[-1, 24, '#bd9c77'],
                      [1, 21, '#5a3821'],
                      [-3, 18, '#2b1e12'],
                      [-4, 20, '#754f2f'],
                      [-2, 1, '#b19068'],
                      [-2, 2, '#70502e'],
                      [-2, 4, '#5f3d1f'],
                      [0, 2, '#5b2f17'],
                      [-2, 19, '#613f21']],
           'estimateHeight': 25,
           'estimateWidth': 25,
           'firstColor': '#e9e1a2',
           'macMax': 2,
           'maskHeight': 40,
           'maskWidth': 180,
           'region': [481, 87, 1002, 163],
           'silent': True,
           'template': '队友等级框图色',
           'threshold': 30}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

from dataclasses import replace


class TeamRoomLiveUI(UI):
    协战队伍 = JOCR(roi=(90, 16, 142, 45), only_rec=True, expected=['^协战队伍$'], threshold=0.55)
    阴界目标 = JOCR(roi=(902, 642, 184, 38), only_rec=True, expected=[r'^目标\s*阴界之门$'], threshold=0.55)
    仅邀请 = JTemplateMatch(template=['live/team_room_invite_only.png'], roi=(412, 632, 239, 58), threshold=[0.88])
    御魂目标 = JTemplateMatch(template=['live/team_room_soul.png'], roi=(846, 631, 134, 56), threshold=[0.88])
    拾层 = JTemplateMatch(template=['live/team_room_floor_10.png'], roi=(955, 631, 91, 56), threshold=[0.9])
    悲鸣 = JTemplateMatch(template=['live/team_room_sorrow.png'], roi=(955, 631, 91, 56), threshold=[0.9])
    神罚 = JTemplateMatch(template=['live/team_room_judgment.png'], roi=(955, 631, 91, 56), threshold=[0.9])
    虚无 = JTemplateMatch(template=['live/team_room_void.png'], roi=(955, 631, 91, 56), threshold=[0.9])
    第一队友空位 = replace(TeamRoomUI.第二队友空位, roi=(515, 147, 271, 221))


LOCATORS.update(TeamRoomLiveUI.locators())
