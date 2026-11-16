"""活动关卡地图。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'event_map'
SCREEN_NAME = '活动关卡地图'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class EventMapUI(UI):
    挑战OR开启 = JTemplateMatch(template=['活动/活动二/挑战OR开启.png'], roi=(444, 54, 397, 90), threshold=[0.8])
    主线 = JCustomRecognition(roi=(5, 92, 302, 257), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/活动二/主线.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    遭遇战 = JCustomRecognition(roi=(5, 92, 302, 257), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/活动二/遭遇战.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    支线 = JCustomRecognition(roi=(5, 95, 279, 293), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/活动二/支线.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})

LOCATORS = EventMapUI.locators()

LEGACY = {('活动二', '主线'): '主线', ('活动二', '挑战OR开启'): '挑战OR开启', ('活动二', '支线'): '支线', ('活动二', '遭遇战'): '遭遇战'}

CLICK_AREAS = {'挑战OR开启': (1056, 539, 88, 86)}

METADATA = {'主线': {'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'isColor': True,
        'region': [5, 92, 307, 349],
        'template': './img/活动/活动二/主线.bmp',
        'threshold': 0.8},
 '挑战OR开启': {'clickRegion': [1056, 539, 1144, 625],
            'region': [444, 54, 841, 144],
            'template': './img/活动/活动二/挑战OR开启.bmp',
            'threshold': 0.8},
 '支线': {'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'isColor': True,
        'region': [5, 95, 284, 388],
        'template': './img/活动/活动二/支线.bmp',
        'threshold': 0.8},
 '遭遇战': {'colorMatchRatio': 0.5,
         'colorSampleCount': 9,
         'colorThreshold': 20,
         'isColor': True,
         'region': [5, 92, 307, 349],
         'template': './img/活动/活动二/遭遇战.bmp',
         'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
