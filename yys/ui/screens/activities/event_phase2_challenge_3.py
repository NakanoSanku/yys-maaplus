"""活动二阶段挑战页样式三。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'event_phase2_challenge_3'
SCREEN_NAME = '活动二阶段挑战页样式三'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class EventPhase2Challenge3UI(UI):
    活动挑战三 = JCustomRecognition(roi=(893, 405, 387, 315), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/活动挑战三.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})

LOCATORS = EventPhase2Challenge3UI.locators()

LEGACY = {('活动二', '活动挑战三'): '活动挑战三'}

CLICK_AREAS = {}

METADATA = {'活动挑战三': {'colorMatchRatio': 0.5,
           'colorSampleCount': 9,
           'colorThreshold': 20,
           'isColor': True,
           'region': [893, 405, 1280, 720],
           'template': './img/活动/活动挑战三.bmp',
           'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
