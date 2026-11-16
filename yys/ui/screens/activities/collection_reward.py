"""藏品获得页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'collection_reward'
SCREEN_NAME = '藏品获得页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class CollectionRewardUI(UI):
    藏品获得 = JCustomRecognition(roi=(369, 187, 543, 103), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#674d38', 'points': [[10, 5, '#27180e'], [1, 5, '#2e2017'], [9, 19, '#62442c'], [9, 3, '#55402f'], [14, 9, '#451212'], [6, 9, '#762222'], [12, 9, '#591919'], [12, 16, '#563a27'], [3, 13, '#83694c'], [1, 9, '#5d1818'], [10, 0, '#372922']], 'tolerance': 15})

LOCATORS = CollectionRewardUI.locators()

LEGACY = {('监听游戏异常', '藏品获得'): '藏品获得'}

CLICK_AREAS = {'藏品获得': (1024, 492, 121, 90)}

METADATA = {'藏品获得': {'clickRegion': [1024, 492, 1145, 582],
          'colorS': [[10, 5, '#27180e'],
                     [1, 5, '#2e2017'],
                     [9, 19, '#62442c'],
                     [9, 3, '#55402f'],
                     [14, 9, '#451212'],
                     [6, 9, '#762222'],
                     [12, 9, '#591919'],
                     [12, 16, '#563a27'],
                     [3, 13, '#83694c'],
                     [1, 9, '#5d1818'],
                     [10, 0, '#372922']],
          'firstColor': '#674d38',
          'region': [369, 187, 912, 290],
          'template': '藏品获得',
          'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
