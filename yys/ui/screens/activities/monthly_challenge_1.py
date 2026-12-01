"""月活动挑战页样式一。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'monthly_challenge_1'
SCREEN_NAME = '月活动挑战页样式一'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class MonthlyChallenge1UI(UI):
    活动挑战一 = JTemplateMatch(template=['活动/活动挑战一.png'], roi=(893, 405, 387, 315), threshold=[0.8])
    阵容解锁 = JCustomRecognition(roi=(503, 345, 761, 366), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/阵容解锁.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    阵容上锁 = JCustomRecognition(roi=(503, 345, 761, 366), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/阵容上锁.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    活动预设 = JTemplateMatch(template=['活动/活动预设.png'], roi=(821, 568, 249, 125), threshold=[0.8])

LOCATORS = MonthlyChallenge1UI.locators()

LEGACY = {('活动', '活动挑战一'): '活动挑战一', ('活动', '阵容上锁'): '阵容上锁', ('活动', '阵容解锁'): '阵容解锁', ('预设阵容', '活动预设'): '活动预设'}

CLICK_AREAS = {}

METADATA = {'活动挑战一': {'region': [893, 405, 1280, 720], 'template': './img/活动/活动挑战一.bmp', 'threshold': 0.8},
 '活动预设': {'disableGesture': True,
          'region': [821, 568, 1070, 693],
          'template': './img/活动/活动预设.bmp',
          'threshold': 0.8},
 '阵容上锁': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [503, 345, 1264, 711],
          'template': './img/活动/阵容上锁.bmp',
          'threshold': 0.8},
 '阵容解锁': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [503, 345, 1264, 711],
          'template': './img/活动/阵容解锁.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[f'^{re.escape(label or "__title_required__")}$'], threshold=0.85)
    }).title
