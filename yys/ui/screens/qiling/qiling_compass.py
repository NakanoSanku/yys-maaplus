"""结契罗盘设置页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_compass'
SCREEN_NAME = '结契罗盘设置页'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ('tests/fixtures/live/qiling/expected.json',)


class QilingCompassUI(UI):
    中级罗盘_图色 = JCustomRecognition(roi=(505, 368, 320, 237), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e0bb59', 'points': [[10, 14, '#daa12f'], [2, 12, '#be892d'], [24, 14, '#fcf8b2'], [8, 15, '#c68815'], [28, 1, '#e0b348'], [29, 4, '#cb9d32'], [13, 9, '#e3b54c'], [9, 7, '#f7e589'], [1, 12, '#b37b1e']], 'tolerance': 15})

LOCATORS = QilingCompassUI.locators()

LEGACY = {('契灵', '中级罗盘_图色'): '中级罗盘_图色'}

CLICK_AREAS = {}

METADATA = {'中级罗盘_图色': {'colorS': [[10, 14, '#daa12f'],
                        [2, 12, '#be892d'],
                        [24, 14, '#fcf8b2'],
                        [8, 15, '#c68815'],
                        [28, 1, '#e0b348'],
                        [29, 4, '#cb9d32'],
                        [13, 9, '#e3b54c'],
                        [9, 7, '#f7e589'],
                        [1, 12, '#b37b1e']],
             'firstColor': '#e0bb59',
             'region': [505, 368, 825, 605],
             'template': '中级罗盘_图色',
             'threshold': 15}}

SETTLEMENTS = {}

DATA = {('契灵', '中级罗盘点击区域'): [618, 430, 705, 520]}

# BEGIN SCREEN CUSTOMIZATIONS

class QilingCompassUI(QilingCompassUI):
    连线三名 = JTemplateMatch(template=['live/qiling_compass_three_shikigami.png'],
                         roi=(532, 628, 232, 62), threshold=[0.9])
    连线推荐 = JTemplateMatch(template=['live/qiling_compass_recommended.png'],
                         roi=(398, 91, 535, 475), threshold=[0.9])
    再次结契 = JTemplateMatch(template=['live/qiling_compass_try_again.png'],
                         roi=(693, 594, 185, 68), threshold=[0.9])
    连续结契次数 = JOCR(roi=(826, 551, 73, 34), expected=[r'^\d+\s*/\s*\d+\s*次?$'], threshold=0.70)


LOCATORS = QilingCompassUI.locators()
