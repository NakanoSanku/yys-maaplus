"""孔雀国·试炼开启确认。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_start_confirm'
SCREEN_NAME = '孔雀国·试炼开启确认'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueStartConfirmUI(UI):
    不再提醒 = JCustomRecognition(roi=(506, 326, 197, 72), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['公用/通用不再提醒未勾选.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    驱散 = JTemplateMatch(template=['六道觉/驱散.png'], roi=(813, 625, 124, 47), threshold=[0.8])
    确定 = JTemplateMatch(template=['六道觉/确定.png'], roi=(1053, 529, 220, 186), threshold=[0.8])

LOCATORS = JueStartConfirmUI.locators()

LEGACY = {('六道觉', '不再提醒'): '不再提醒', ('六道觉', '确定'): '确定', ('六道觉', '驱散'): '驱散'}

CLICK_AREAS = {'驱散': (923, 274, 299, 311)}

METADATA = {'不再提醒': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [506, 326, 703, 398],
          'template': './img/公用/通用不再提醒未勾选.bmp',
          'threshold': 0.8},
 '确定': {'region': [1053, 529, 1273, 715], 'template': './img/六道觉/确定.bmp', 'threshold': 0.8},
 '驱散': {'clickRegion': [923, 274, 1222, 585],
        'region': [813, 625, 937, 672],
        'template': './img/六道觉/驱散.png',
        'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
