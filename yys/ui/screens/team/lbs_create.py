"""现世队伍创建页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'lbs_create'
SCREEN_NAME = '现世队伍创建页'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class LbsCreateUI(UI):
    LBS现世_策划鼠 = JTemplateMatch(template=['测试/策划鼠.png'], roi=(1017, 484, 239, 223), threshold=[0.8])
    LBS现世_确定 = JTemplateMatch(template=['测试/确定.png'], roi=(542, 409, 227, 130), threshold=[0.8])
    LBS现世_创建 = JCustomRecognition(roi=(527, 449, 207, 125), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['测试/创建.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    测试_策划鼠 = JTemplateMatch(template=['测试/策划鼠.png'], roi=(1017, 484, 239, 223), threshold=[0.8])
    测试_确定 = JTemplateMatch(template=['测试/确定.png'], roi=(542, 409, 227, 130), threshold=[0.8])
    测试_创建 = JCustomRecognition(roi=(527, 449, 207, 125), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['测试/创建.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})

LOCATORS = LbsCreateUI.locators()

LEGACY = {('LBS现世', '创建'): 'LBS现世_创建',
 ('LBS现世', '确定'): 'LBS现世_确定',
 ('LBS现世', '策划鼠'): 'LBS现世_策划鼠',
 ('测试', '创建'): '测试_创建',
 ('测试', '确定'): '测试_确定',
 ('测试', '策划鼠'): '测试_策划鼠'}

CLICK_AREAS = {}

METADATA = {'LBS现世_创建': {'colorMatchRatio': 0.5,
              'colorSampleCount': 9,
              'colorThreshold': 20,
              'disableGesture': True,
              'isColor': True,
              'region': [527, 449, 734, 574],
              'template': './img/测试/创建.bmp',
              'threshold': 0.8},
 'LBS现世_确定': {'region': [542, 409, 769, 539], 'template': './img/测试/确定.bmp', 'threshold': 0.8},
 'LBS现世_策划鼠': {'region': [1017, 484, 1256, 707], 'template': './img/测试/策划鼠.bmp', 'threshold': 0.8},
 '测试_创建': {'colorMatchRatio': 0.5,
           'colorSampleCount': 9,
           'colorThreshold': 20,
           'disableGesture': True,
           'isColor': True,
           'region': [527, 449, 734, 574],
           'template': './img/测试/创建.bmp',
           'threshold': 0.8},
 '测试_确定': {'region': [542, 409, 769, 539], 'template': './img/测试/确定.bmp', 'threshold': 0.8},
 '测试_策划鼠': {'region': [1017, 484, 1256, 707], 'template': './img/测试/策划鼠.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
