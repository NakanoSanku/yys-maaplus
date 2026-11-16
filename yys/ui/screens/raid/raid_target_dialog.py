"""突破对手详情页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'raid_target_dialog'
SCREEN_NAME = '突破对手详情页'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()


class RaidTargetDialogUI(UI):
    个突_进攻 = JTemplateMatch(template=['突破/进攻.png'], roi=(128, 122, 1152, 598), threshold=[0.7])
    阵容上锁 = JTemplateMatch(template=['突破/阵容上锁.png'], roi=(794, 562, 91, 74), threshold=[0.8])
    阵容解锁 = JTemplateMatch(template=['突破/阵容解锁.png'], roi=(794, 562, 91, 74), threshold=[0.8])
    式神录 = JCustomRecognition(roi=(1175, 578, 104, 122), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['公用/式神录.png'], 'thresholds': [0.9], 'tolerance': 8, 'samples': 1, 'ratio': 0.7})
    寮突上锁 = JTemplateMatch(template=['突破/寮突/寮突上锁.png'], roi=(173, 586, 97, 63), threshold=[0.8])
    寮突解锁 = JTemplateMatch(template=['突破/寮突/寮突解锁.png'], roi=(173, 586, 97, 63), threshold=[0.8])
    进攻 = JTemplateMatch(template=['突破/进攻.png'], roi=(395, 115, 716, 597), threshold=[0.7])
    个突寮突预设 = JTemplateMatch(template=['阵容预设/个突寮突预设.png'], roi=(1161, 499, 112, 194), threshold=[0.8])

LOCATORS = RaidTargetDialogUI.locators()

LEGACY = {('个人突破', '个突_进攻'): '个突_进攻',
 ('个人突破', '阵容上锁'): '阵容上锁',
 ('个人突破', '阵容解锁'): '阵容解锁',
 ('寮突', '寮突上锁'): '寮突上锁',
 ('寮突', '寮突解锁'): '寮突解锁',
 ('寮突', '式神录'): '式神录',
 ('寮突', '进攻'): '进攻',
 ('预设阵容', '个突寮突预设'): '个突寮突预设'}

CLICK_AREAS = {}

METADATA = {'个突_进攻': {'region': [128, 122, 1280, 720], 'template': './img/突破/进攻.bmp', 'threshold': 0.7},
 '个突寮突预设': {'disableGesture': True,
            'region': [1161, 499, 1273, 693],
            'template': './img/阵容预设/个突寮突预设.bmp',
            'threshold': 0.8},
 '寮突上锁': {'region': [173, 586, 270, 649], 'template': './img/突破/寮突/寮突上锁.bmp', 'threshold': 0.8},
 '寮突解锁': {'region': [173, 586, 270, 649], 'template': './img/突破/寮突/寮突解锁.bmp', 'threshold': 0.8},
 '式神录': {'colorThreshold': 8,
         'isColor': True,
         'region': [1175, 578, 1279, 700],
         'template': './img/公用/式神录.bmp'},
 '进攻': {'region': [395, 115, 1111, 712], 'template': './img/突破/进攻.bmp', 'threshold': 0.7},
 '阵容上锁': {'disableGesture': True,
          'region': [794, 562, 885, 636],
          'template': './img/突破/阵容上锁.bmp',
          'threshold': 0.8},
 '阵容解锁': {'disableGesture': True,
          'region': [794, 562, 885, 636],
          'template': './img/突破/阵容解锁.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
