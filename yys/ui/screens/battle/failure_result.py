"""战斗失败结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'failure_result'
SCREEN_NAME = '战斗失败结算页'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class FailureResultUI(UI):
    imageTemplates_失败结算通用 = JTemplateMatch(template=['结算/失败结算通用.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    imageTemplates_失败结算 = JTemplateMatch(template=['结算/失败结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_失败结算通用 = JCustomRecognition(roi=(693, 376, 131, 73), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['结算/失败结算通用.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    settlements_settleFail = JTemplateMatch(template=['结算/失败结算.png'], roi=(316, 450, 207, 161), threshold=[0.8])
    失败结算 = JTemplateMatch(template=['结算/失败结算.png'], roi=(316, 450, 207, 161), threshold=[0.8])

LOCATORS = FailureResultUI.locators()

LEGACY = {('结算', 'imageTemplates/失败结算'): 'imageTemplates_失败结算',
 ('结算', 'imageTemplates/失败结算通用'): 'imageTemplates_失败结算通用',
 ('结算', 'settlements/settleFail'): 'settlements_settleFail',
 ('结算', 'settlements/失败结算通用'): 'settlements_失败结算通用',
 ('返回', '失败结算'): '失败结算'}

CLICK_AREAS = {}

METADATA = {'imageTemplates_失败结算': {'template': './img/结算/失败结算.bmp'},
 'imageTemplates_失败结算通用': {'template': './img/结算/失败结算通用.bmp'},
 'settlements_settleFail': {'region': [316, 450, 523, 611],
                            'template': './img/结算/失败结算.bmp',
                            'threshold': 0.8},
 'settlements_失败结算通用': {'isColor': True,
                        'region': [693, 376, 824, 449],
                        'template': './img/结算/失败结算通用.bmp',
                        'threshold': 0.8},
 '失败结算': {'region': [316, 450, 523, 611], 'template': './img/结算/失败结算.bmp', 'threshold': 0.8}}

SETTLEMENTS = {'settlements_settleFail': {'areas': [(1147, 465, 122, 140), (794, 636, 385, 75)], 'method': 1},
 'settlements_失败结算通用': {'areas': [(1028, 361, 240, 301)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
