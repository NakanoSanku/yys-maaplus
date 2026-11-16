"""月之海·岛屿详情。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_island'
SCREEN_NAME = '月之海·岛屿详情'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoIslandUI(UI):
    鏖战之屿 = JTemplateMatch(template=['六道椒图/鏖战之屿.png'], roi=(78, 11, 170, 60), threshold=[0.8])
    混沌之屿 = JTemplateMatch(template=['六道椒图/混沌之屿.png'], roi=(78, 11, 170, 60), threshold=[0.8])
    星之屿一 = JTemplateMatch(template=['六道椒图/星之屿一.png'], roi=(78, 11, 170, 60), threshold=[0.8])
    普通一 = JTemplateMatch(template=['六道椒图/普通.png'], roi=(387, 179, 90, 87), threshold=[0.8])
    精英 = JTemplateMatch(template=['六道椒图/精英.png'], roi=(589, 170, 85, 107), threshold=[0.8])
    神秘一 = JTemplateMatch(template=['六道椒图/神秘一.png'], roi=(78, 11, 170, 60), threshold=[0.8])
    普通 = JTemplateMatch(template=['六道椒图/普通.png'], roi=(693, 209, 86, 85), threshold=[0.8])
    挑战小怪 = JTemplateMatch(template=['六道椒图/挑战小怪.png'], roi=(1050, 532, 222, 184), threshold=[0.7])
    离开 = JTemplateMatch(template=['六道椒图/离开.png'], roi=(1151, 565, 113, 123), threshold=[0.8])
    混沌离开 = JTemplateMatch(template=['六道椒图/混沌离开.png'], roi=(1131, 570, 113, 128), threshold=[0.7])
    阵容解锁 = JTemplateMatch(template=['六道椒图/阵容解锁.png'], roi=(945, 659, 96, 47), threshold=[0.85])
    阵容上锁 = JTemplateMatch(template=['六道椒图/阵容上锁.png'], roi=(945, 659, 96, 47), threshold=[0.85])
    攻略 = JTemplateMatch(template=['六道椒图/攻略.png'], roi=(67, 0, 364, 100), threshold=[0.7])

LOCATORS = LiudaoIslandUI.locators()

LEGACY = {('六道椒图', '挑战小怪'): '挑战小怪',
 ('六道椒图', '攻略'): '攻略',
 ('六道椒图', '星之屿一'): '星之屿一',
 ('六道椒图', '普通'): '普通',
 ('六道椒图', '普通一'): '普通一',
 ('六道椒图', '混沌之屿'): '混沌之屿',
 ('六道椒图', '混沌离开'): '混沌离开',
 ('六道椒图', '神秘一'): '神秘一',
 ('六道椒图', '离开'): '离开',
 ('六道椒图', '精英'): '精英',
 ('六道椒图', '鏖战之屿'): '鏖战之屿',
 ('六道椒图', '阵容上锁'): '阵容上锁',
 ('六道椒图', '阵容解锁'): '阵容解锁'}

CLICK_AREAS = {'普通': (770, 286, 135, 132), '普通一': (423, 279, 139, 81), '精英': (640, 260, 124, 112)}

METADATA = {'挑战小怪': {'region': [1050, 532, 1272, 716], 'template': './img/六道椒图/挑战小怪.bmp', 'threshold': 0.7},
 '攻略': {'region': [67, 0, 431, 100], 'template': './img/六道椒图/攻略.bmp', 'threshold': 0.7},
 '星之屿一': {'region': [78, 11, 248, 71], 'template': './img/六道椒图/星之屿一.bmp', 'threshold': 0.8},
 '普通': {'clickRegion': [770, 286, 905, 418],
        'region': [693, 209, 779, 294],
        'template': './img/六道椒图/普通.bmp',
        'threshold': 0.8},
 '普通一': {'clickRegion': [423, 279, 562, 360],
         'region': [387, 179, 477, 266],
         'template': './img/六道椒图/普通.bmp',
         'threshold': 0.8},
 '混沌之屿': {'region': [78, 11, 248, 71], 'template': './img/六道椒图/混沌之屿.bmp', 'threshold': 0.8},
 '混沌离开': {'region': [1131, 570, 1244, 698], 'template': './img/六道椒图/混沌离开.bmp', 'threshold': 0.7},
 '神秘一': {'region': [78, 11, 248, 71], 'template': './img/六道椒图/神秘一.bmp', 'threshold': 0.8},
 '离开': {'region': [1151, 565, 1264, 688], 'template': './img/六道椒图/离开.bmp', 'threshold': 0.8},
 '精英': {'clickRegion': [640, 260, 764, 372],
        'region': [589, 170, 674, 277],
        'template': './img/六道椒图/精英.bmp',
        'threshold': 0.8},
 '鏖战之屿': {'region': [78, 11, 248, 71], 'template': './img/六道椒图/鏖战之屿.bmp', 'threshold': 0.8},
 '阵容上锁': {'region': [945, 659, 1041, 706], 'template': './img/六道椒图/阵容上锁.bmp', 'threshold': 0.85},
 '阵容解锁': {'region': [945, 659, 1041, 706], 'template': './img/六道椒图/阵容解锁.bmp', 'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
