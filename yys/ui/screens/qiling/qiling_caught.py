"""契灵捕获成功页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_caught'
SCREEN_NAME = '契灵捕获成功页'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ('tests/fixtures/live/qiling/expected.json',)


class QilingCaughtUI(UI):
    捕获成功_图色 = JCustomRecognition(roi=(698, 19, 255, 477), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#634c27', 'points': [[35, 5, '#c2ab6f'], [23, 3, '#e0c885'], [16, 8, '#6a502a'], [19, 11, '#dfc884'], [3, 10, '#a28c57'], [48, 6, '#563c1d'], [14, 9, '#c0a86d'], [46, 3, '#7c643a'], [25, 3, '#e5ce89'], [32, 2, '#a68d59'], [37, 5, '#644a27']], 'tolerance': 15})
    契灵达摩结算 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(472, 554, 145, 101), threshold=[0.8])

LOCATORS = QilingCaughtUI.locators()

LEGACY = {('契灵', '契灵达摩结算'): '契灵达摩结算', ('契灵', '捕获成功_图色'): '捕获成功_图色'}

CLICK_AREAS = {}

METADATA = {'契灵达摩结算': {'region': [472, 554, 617, 655], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8},
 '捕获成功_图色': {'colorS': [[35, 5, '#c2ab6f'],
                        [23, 3, '#e0c885'],
                        [16, 8, '#6a502a'],
                        [19, 11, '#dfc884'],
                        [3, 10, '#a28c57'],
                        [48, 6, '#563c1d'],
                        [14, 9, '#c0a86d'],
                        [46, 3, '#7c643a'],
                        [25, 3, '#e5ce89'],
                        [32, 2, '#a68d59'],
                        [37, 5, '#644a27']],
             'firstColor': '#634c27',
             'region': [698, 19, 953, 496],
             'template': '捕获成功_图色',
             'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
