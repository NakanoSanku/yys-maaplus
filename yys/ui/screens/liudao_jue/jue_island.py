"""孔雀国·岛屿详情。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_island'
SCREEN_NAME = '孔雀国·岛屿详情'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueIslandUI(UI):
    阵容上锁 = JTemplateMatch(template=['六道觉/阵容上锁.png'], roi=(934, 636, 82, 63), threshold=[0.8])
    阵容解锁 = JTemplateMatch(template=['六道觉/阵容解锁.png'], roi=(934, 636, 82, 63), threshold=[0.8])
    挑战 = JTemplateMatch(template=['六道觉/挑战.png'], roi=(1055, 515, 214, 197), threshold=[0.8])
    离开 = JTemplateMatch(template=['六道觉/离开.png'], roi=(1112, 600, 139, 116), threshold=[0.8])
    神秘之屿 = JTemplateMatch(template=['六道觉/神秘之屿.png'], roi=(78, 7, 172, 71), threshold=[0.8])
    宁息之屿 = JTemplateMatch(template=['六道觉/宁息之屿.png'], roi=(87, 9, 148, 66), threshold=[0.8])
    混沌之屿 = JTemplateMatch(template=['六道觉/混沌之屿.png'], roi=(78, 7, 172, 71), threshold=[0.8])
    鏖战之屿 = JTemplateMatch(template=['六道觉/鏖战之屿.png'], roi=(82, 2, 154, 77), threshold=[0.8])
    精英怪 = JTemplateMatch(template=['六道觉/精英怪.png'], roi=(598, 180, 79, 86), threshold=[0.8])
    绽放之屿 = JTemplateMatch(template=['六道觉/绽放之屿.png'], roi=(87, 9, 148, 66), threshold=[0.8])
    进入按钮 = JTemplateMatch(template=['六道觉/进入按钮.png'], roi=(636, 381, 228, 104), threshold=[0.8])
    攻略 = JTemplateMatch(template=['六道觉/攻略.png'], roi=(4, 1, 391, 99), threshold=[0.8])

LOCATORS = JueIslandUI.locators()

LEGACY = {('六道觉', '宁息之屿'): '宁息之屿',
 ('六道觉', '挑战'): '挑战',
 ('六道觉', '攻略'): '攻略',
 ('六道觉', '混沌之屿'): '混沌之屿',
 ('六道觉', '神秘之屿'): '神秘之屿',
 ('六道觉', '离开'): '离开',
 ('六道觉', '精英怪'): '精英怪',
 ('六道觉', '绽放之屿'): '绽放之屿',
 ('六道觉', '进入按钮'): '进入按钮',
 ('六道觉', '鏖战之屿'): '鏖战之屿',
 ('六道觉', '阵容上锁'): '阵容上锁',
 ('六道觉', '阵容解锁'): '阵容解锁'}

CLICK_AREAS = {'精英怪': (663, 212, 136, 163), '鏖战之屿': (772, 247, 150, 170)}

METADATA = {'宁息之屿': {'region': [87, 9, 235, 75], 'template': './img/六道觉/宁息之屿.bmp', 'threshold': 0.8},
 '挑战': {'region': [1055, 515, 1269, 712], 'template': './img/六道觉/挑战.bmp', 'threshold': 0.8},
 '攻略': {'region': [4, 1, 395, 100], 'template': './img/六道觉/攻略.bmp', 'threshold': 0.8},
 '混沌之屿': {'region': [78, 7, 250, 78], 'template': './img/六道觉/混沌之屿.bmp', 'threshold': 0.8},
 '神秘之屿': {'region': [78, 7, 250, 78], 'template': './img/六道觉/神秘之屿.bmp', 'threshold': 0.8},
 '离开': {'region': [1112, 600, 1251, 716], 'template': './img/六道觉/离开.bmp', 'threshold': 0.8},
 '精英怪': {'clickRegion': [663, 212, 799, 375],
         'region': [598, 180, 677, 266],
         'template': './img/六道觉/精英怪.bmp',
         'threshold': 0.8},
 '绽放之屿': {'region': [87, 9, 235, 75], 'template': './img/六道觉/绽放之屿.bmp', 'threshold': 0.8},
 '进入按钮': {'region': [636, 381, 864, 485], 'template': './img/六道觉/进入按钮.bmp', 'threshold': 0.8},
 '鏖战之屿': {'clickRegion': [772, 247, 922, 417],
          'region': [82, 2, 236, 79],
          'template': './img/六道觉/鏖战之屿.bmp',
          'threshold': 0.8},
 '阵容上锁': {'region': [934, 636, 1016, 699], 'template': './img/六道觉/阵容上锁.bmp', 'threshold': 0.8},
 '阵容解锁': {'region': [934, 636, 1016, 699], 'template': './img/六道觉/阵容解锁.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
