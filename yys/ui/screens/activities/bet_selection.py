"""对弈竞猜选边页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bet_selection'
SCREEN_NAME = '对弈竞猜选边页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class BetSelectionUI(UI):
    选边界面 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#a7693d', 'points': [[527, -23, '#f8f3e0'], [32, 109, '#a13636'], [1140, 118, '#243e6d'], [113, 320, '#ab7f59'], [1075, 310, '#272420']], 'tolerance': 30})

LOCATORS = BetSelectionUI.locators()

LEGACY = {('对弈竞猜', '选边界面'): '选边界面'}

CLICK_AREAS = {}

METADATA = {'选边界面': {'colorS': [[527, -23, '#f8f3e0'],
                     [32, 109, '#a13636'],
                     [1140, 118, '#243e6d'],
                     [113, 320, '#ab7f59'],
                     [1075, 310, '#272420']],
          'firstColor': '#a7693d',
          'region': [0, 0, 1280, 720],
          'template': '选边界面',
          'threshold': 30}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
