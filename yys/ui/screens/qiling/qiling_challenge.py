"""契灵结契挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_challenge'
SCREEN_NAME = '契灵结契挑战页'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ()


class QilingChallengeUI(UI):
    阵容助手 = JTemplateMatch(template=['公用/阵容助手.png'], roi=(198, 4, 302, 83), threshold=[0.8])
    契灵红叉 = JTemplateMatch(template=['副本/契灵/契灵红叉.png'], roi=(864, 35, 138, 100), threshold=[0.8])
    契灵上锁 = JTemplateMatch(template=['副本/契灵/契灵上锁.png'], roi=(658, 611, 141, 94), threshold=[0.8])
    契灵解锁 = JTemplateMatch(template=['副本/契灵/契灵解锁.png'], roi=(658, 611, 141, 94), threshold=[0.8])
    放弃结契 = JTemplateMatch(template=['副本/契灵/放弃结契.png'], roi=(362, 582, 252, 85), threshold=[0.8])
    求援 = JTemplateMatch(template=['副本/契灵/求援.png'], roi=(924, 549, 167, 147), threshold=[0.8])
    挑战 = JCustomRecognition(roi=(1091, 538, 179, 165), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/契灵/挑战.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    探查契灵预设 = JTemplateMatch(template=['阵容预设/探查契灵预设.png'], roi=(672, 511, 446, 163), threshold=[0.8])
    结契队伍预设 = JTemplateMatch(template=['阵容预设/探查契灵预设.png'], roi=(756, 548, 78, 67), threshold=[0.9])

LOCATORS = QilingChallengeUI.locators()

LEGACY = {('契灵', '契灵上锁'): '契灵上锁',
 ('契灵', '契灵红叉'): '契灵红叉',
 ('契灵', '契灵解锁'): '契灵解锁',
 ('契灵', '挑战'): '挑战',
 ('契灵', '放弃结契'): '放弃结契',
 ('契灵', '求援'): '求援',
 ('契灵', '阵容助手'): '阵容助手',
 ('预设阵容', '探查契灵预设'): '探查契灵预设'}

CLICK_AREAS = {'放弃结契': (406, 605, 174, 39)}

METADATA = {'契灵上锁': {'region': [658, 611, 799, 705], 'template': './img/副本/契灵/契灵上锁.bmp', 'threshold': 0.8},
 '契灵红叉': {'region': [864, 35, 1002, 135], 'template': './img/副本/契灵/契灵红叉.bmp', 'threshold': 0.8},
 '契灵解锁': {'region': [658, 611, 799, 705], 'template': './img/副本/契灵/契灵解锁.bmp', 'threshold': 0.8},
 '挑战': {'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'disableGesture': True,
        'isColor': True,
        'region': [1091, 538, 1270, 703],
        'template': './img/副本/契灵/挑战.png',
        'threshold': 0.8},
 '探查契灵预设': {'disableGesture': True,
            'region': [672, 511, 1118, 674],
            'template': './img/阵容预设/探查契灵预设.bmp',
            'threshold': 0.8},
 '放弃结契': {'clickRegion': [406, 605, 580, 644],
          'region': [362, 582, 614, 667],
          'template': './img/副本/契灵/放弃结契.bmp',
          'threshold': 0.8},
 '求援': {'region': [924, 549, 1091, 696], 'template': './img/副本/契灵/求援.bmp', 'threshold': 0.8},
 '阵容助手': {'region': [198, 4, 500, 87], 'template': './img/公用/阵容助手.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

from ....dungeon_choices import QILING_TARGETS


class QilingChallengeUI(QilingChallengeUI):
    契灵名称 = JOCR(roi=(315, 203, 73, 140), expected=['^(?:' + '|'.join(QILING_TARGETS) + ')$'],
                  threshold=0.25)


LOCATORS = QilingChallengeUI.locators()
