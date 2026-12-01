"""契灵组队房间。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

from ..team.team_room import TeamRoomUI

SCREEN_ID = 'qiling_team_room'
SCREEN_NAME = '契灵组队房间'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ()


class QilingTeamRoomUI(UI):
    组队挑战 = JTemplateMatch(template=['副本/契灵/组队挑战.png'], roi=(1098, 569, 182, 151), threshold=[0.8])
    队友等级框 = JCustomRecognition(roi=(496, 92, 34, 33), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#eee0a4', 'points': [[-2, 1, '#af906a'], [1, 1, '#b8a372'], [0, 2, '#593017'], [0, 2, '#593017'], [-2, 3, '#563619'], [0, 22, '#57311e'], [-1, 22, '#5c2e17'], [1, 22, '#553322'], [0, 22, '#57311e'], [11, 12, '#846746'], [-1, 21, '#5f381d'], [-1, 21, '#5f381d']], 'tolerance': 20})
    点击加号 = JCustomRecognition(roi=(515, 73, 250, 395), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d9c9b9', 'points': [[90, -7, '#cdbeb3'], [45, -46, '#dfd0c1'], [49, 44, '#dbc8b3'], [47, 20, '#ffffe8'], [46, 6, '#fefef8'], [46, -7, '#fefdfd'], [46, -16, '#fefef8'], [28, -3, '#fefefe'], [58, -4, '#fffff5'], [45, -3, '#fffffe']], 'tolerance': 15})

LOCATORS = QilingTeamRoomUI.locators()

LEGACY = {('契灵', '点击加号'): '点击加号', ('契灵', '组队挑战'): '组队挑战', ('契灵', '队友等级框'): '队友等级框'}

CLICK_AREAS = {}

METADATA = {'点击加号': {'colorS': [[90, -7, '#cdbeb3'],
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
          'region': [515, 73, 765, 468],
          'silent': True,
          'template': '点击加号',
          'threshold': 15},
 '组队挑战': {'region': [1098, 569, 1280, 720], 'template': './img/副本/契灵/组队挑战.bmp', 'threshold': 0.8},
 '队友等级框': {'colorS': [[-2, 1, '#af906a'],
                      [1, 1, '#b8a372'],
                      [0, 2, '#593017'],
                      [0, 2, '#593017'],
                      [-2, 3, '#563619'],
                      [0, 22, '#57311e'],
                      [-1, 22, '#5c2e17'],
                      [1, 22, '#553322'],
                      [0, 22, '#57311e'],
                      [11, 12, '#846746'],
                      [-1, 21, '#5f381d'],
                      [-1, 21, '#5f381d']],
           'disableGesture': True,
           'firstColor': '#eee0a4',
           'region': [496, 92, 530, 125],
           'silent': True,
           'template': '队友等级框图色',
           'threshold': 20}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class QilingRoomLiveUI(UI):
    契灵目标 = JOCR(roi=(910, 638, 122, 39), expected=['^契灵之境$'], threshold=0.75)


LOCATORS.update(QilingRoomLiveUI.locators())


def team_room(tick):
    return bool(tick.match(TeamRoomUI.组队界面) and tick.match(QilingRoomLiveUI.契灵目标))
