"""活动剧情页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'event_story'
SCREEN_NAME = '活动剧情页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class EventStoryUI(UI):
    跳过 = JCustomRecognition(roi=(1097, 2, 170, 80), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/活动二/跳过.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    跳过一 = JCustomRecognition(roi=(1114, 23, 129, 53), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/活动二/跳过一.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    跳过剧情 = JTemplateMatch(template=['活动/活动二/跳过剧情.png'], roi=(1171, 113, 100, 98), threshold=[0.8])

LOCATORS = EventStoryUI.locators()

LEGACY = {('活动二', '跳过'): '跳过', ('活动二', '跳过一'): '跳过一', ('活动二', '跳过剧情'): '跳过剧情'}

CLICK_AREAS = {}

METADATA = {'跳过': {'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'isColor': True,
        'region': [1097, 2, 1267, 82],
        'template': './img/活动/活动二/跳过.bmp',
        'threshold': 0.8},
 '跳过一': {'colorMatchRatio': 0.5,
         'colorSampleCount': 9,
         'colorThreshold': 20,
         'isColor': True,
         'region': [1114, 23, 1243, 76],
         'template': './img/活动/活动二/跳过一.bmp',
         'threshold': 0.8},
 '跳过剧情': {'region': [1171, 113, 1271, 211], 'template': './img/活动/活动二/跳过剧情.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
