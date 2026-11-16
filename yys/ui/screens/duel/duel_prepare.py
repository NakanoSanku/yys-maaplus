"""斗技式神准备页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'duel_prepare'
SCREEN_NAME = '斗技式神准备页'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()


class DuelPrepareUI(UI):
    斗技自动上阵 = JTemplateMatch(template=['斗技/自动上阵.png'], roi=(5, 56, 167, 209), threshold=[0.7])

LOCATORS = DuelPrepareUI.locators()

LEGACY = {('斗技', '斗技自动上阵'): '斗技自动上阵'}

CLICK_AREAS = {}

METADATA = {'斗技自动上阵': {'region': [5, 56, 172, 265], 'template': './img/斗技/自动上阵.bmp', 'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
