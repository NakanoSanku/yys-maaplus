"""竞速结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'secret_race_result'
SCREEN_NAME = '竞速结算页'
SCENARIO = 'secret'
SCENARIO_NAME = '秘闻副本'
FIXTURES = ()


class SecretRaceResultUI(UI):
    colorPatterns_竞速结算 = JCustomRecognition(roi=(946, 364, 318, 340), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ddb16d', 'points': [[16, 22, '#866350'], [22, 15, '#d7bd91'], [18, 15, '#eed3a4'], [21, 16, '#e3cca0'], [11, 6, '#f0d6ab'], [7, 4, '#8a4d28'], [15, 29, '#deb16c'], [39, 3, '#daad64'], [18, 4, '#eed29f'], [35, 32, '#89451b'], [36, 30, '#dcb06c']], 'tolerance': 15})
    settlements_竞速结算 = JCustomRecognition(roi=(946, 364, 318, 340), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ddb16d', 'points': [[16, 22, '#866350'], [22, 15, '#d7bd91'], [18, 15, '#eed3a4'], [21, 16, '#e3cca0'], [11, 6, '#f0d6ab'], [7, 4, '#8a4d28'], [15, 29, '#deb16c'], [39, 3, '#daad64'], [18, 4, '#eed29f'], [35, 32, '#89451b'], [36, 30, '#dcb06c']], 'tolerance': 15})

LOCATORS = SecretRaceResultUI.locators()

LEGACY = {('结算', 'colorPatterns/竞速结算'): 'colorPatterns_竞速结算', ('结算', 'settlements/竞速结算'): 'settlements_竞速结算'}

CLICK_AREAS = {}

METADATA = {'colorPatterns_竞速结算': {'colorS': [[16, 22, '#866350'],
                                   [22, 15, '#d7bd91'],
                                   [18, 15, '#eed3a4'],
                                   [21, 16, '#e3cca0'],
                                   [11, 6, '#f0d6ab'],
                                   [7, 4, '#8a4d28'],
                                   [15, 29, '#deb16c'],
                                   [39, 3, '#daad64'],
                                   [18, 4, '#eed29f'],
                                   [35, 32, '#89451b'],
                                   [36, 30, '#dcb06c']],
                        'firstColor': '#ddb16d',
                        'region': [946, 364, 1264, 704],
                        'threshold': 15},
 'settlements_竞速结算': {'colorS': [[16, 22, '#866350'],
                                 [22, 15, '#d7bd91'],
                                 [18, 15, '#eed3a4'],
                                 [21, 16, '#e3cca0'],
                                 [11, 6, '#f0d6ab'],
                                 [7, 4, '#8a4d28'],
                                 [15, 29, '#deb16c'],
                                 [39, 3, '#daad64'],
                                 [18, 4, '#eed29f'],
                                 [35, 32, '#89451b'],
                                 [36, 30, '#dcb06c']],
                      'firstColor': '#ddb16d',
                      'region': [946, 364, 1264, 704],
                      'threshold': 15}}

SETTLEMENTS = {'settlements_竞速结算': {'areas': [(819, 170, 328, 242)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
