"""阵容预设面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'preset'
SCREEN_NAME = '阵容预设面板'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class PresetUI(UI):
    出战 = JCustomRecognition(roi=(250, 250, 800, 450), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['阵容预设/出战.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    预设滑块 = JTemplateMatch(template=['阵容预设/预设滑块.png'], roi=(753, 152, 519, 564), threshold=[0.85])

LOCATORS = PresetUI.locators()

LEGACY = {('预设阵容', '出战'): '出战', ('预设阵容', '预设滑块'): '预设滑块'}

CLICK_AREAS = {'预设滑块': (208, 668, 230, 48)}

METADATA = {'出战': {'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'disableGesture': True,
        'isColor': True,
        'region': [250, 250, 1050, 700],
        'template': './img/阵容预设/出战.bmp',
        'threshold': 0.8},
 '预设滑块': {'clickRegion': [208, 668, 438, 716],
          'disableGesture': True,
          'region': [753, 152, 1272, 716],
          'template': './img/阵容预设/预设滑块.bmp',
          'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
