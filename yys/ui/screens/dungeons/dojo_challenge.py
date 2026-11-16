"""道馆挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'dojo_challenge'
SCREEN_NAME = '道馆挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()


class DojoChallengeUI(UI):
    道馆挑战 = JCustomRecognition(roi=(1077, 506, 192, 202), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/道馆/道馆挑战.png'], 'thresholds': [0.8], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    馆主 = JTemplateMatch(template=['突破/道馆/馆主.png'], roi=(659, 136, 116, 62), threshold=[0.8])

LOCATORS = DojoChallengeUI.locators()

LEGACY = {('寮突', '道馆挑战'): '道馆挑战', ('寮突', '馆主'): '馆主'}

CLICK_AREAS = {}

METADATA = {'道馆挑战': {'colorThreshold': 5,
          'isColor': True,
          'region': [1077, 506, 1269, 708],
          'skipStuckCheck': True,
          'template': './img/突破/道馆/道馆挑战.bmp',
          'threshold': 0.8},
 '馆主': {'region': [659, 136, 775, 198], 'template': './img/突破/道馆/馆主.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
