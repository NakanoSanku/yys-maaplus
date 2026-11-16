"""月活动挑战页样式二。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'monthly_challenge_2'
SCREEN_NAME = '月活动挑战页样式二'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class MonthlyChallenge2UI(UI):
    活动挑战二 = JTemplateMatch(template=['活动/活动挑战二.png'], roi=(893, 405, 387, 315), threshold=[0.8])
    阵容解锁一 = JCustomRecognition(roi=(503, 345, 761, 366), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/阵容解锁一.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    阵容上锁一 = JCustomRecognition(roi=(503, 345, 761, 366), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/阵容上锁一.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})

LOCATORS = MonthlyChallenge2UI.locators()

LEGACY = {('活动', '活动挑战二'): '活动挑战二', ('活动', '阵容上锁一'): '阵容上锁一', ('活动', '阵容解锁一'): '阵容解锁一'}

CLICK_AREAS = {}

METADATA = {'活动挑战二': {'region': [893, 405, 1280, 720], 'template': './img/活动/活动挑战二.bmp', 'threshold': 0.8},
 '阵容上锁一': {'colorMatchRatio': 0.5,
           'colorSampleCount': 9,
           'colorThreshold': 20,
           'disableGesture': True,
           'isColor': True,
           'region': [503, 345, 1264, 711],
           'template': './img/活动/阵容上锁一.bmp',
           'threshold': 0.8},
 '阵容解锁一': {'colorMatchRatio': 0.5,
           'colorSampleCount': 9,
           'colorThreshold': 20,
           'disableGesture': True,
           'isColor': True,
           'region': [503, 345, 1264, 711],
           'template': './img/活动/阵容解锁一.bmp',
           'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
