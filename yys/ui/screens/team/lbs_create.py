"""现世队伍创建页。"""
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
