"""孔雀国·备战技能面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_prepare'
SCREEN_NAME = '孔雀国·备战技能面板'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JuePrepareUI(UI):
    备战按钮 = JTemplateMatch(template=['六道觉/备战按钮.png'], roi=(0, 550, 1280, 170), threshold=[0.7])
    备战界面 = JTemplateMatch(template=['六道觉/备战界面.png'], roi=(83, 12, 118, 56), threshold=[0.8])
    力量强化0 = JTemplateMatch(template=['六道觉/力量强化备战.png'], roi=(1042, 127, 140, 112), threshold=[0.8])
    力量强化1 = JTemplateMatch(template=['六道觉/力量强化1.png'], roi=(1056, 139, 55, 44), threshold=[0.9])
    力量强化2 = JTemplateMatch(template=['六道觉/力量强化2.png'], roi=(1056, 139, 55, 44), threshold=[0.9])
    力量强化3 = JTemplateMatch(template=['六道觉/力量强化3.png'], roi=(1056, 139, 55, 44), threshold=[0.9])
    力量强化4 = JTemplateMatch(template=['六道觉/力量强化4.png'], roi=(1056, 139, 55, 44), threshold=[0.9])
    力量强化5 = JTemplateMatch(template=['六道觉/力量强化5.png'], roi=(1056, 139, 55, 44), threshold=[0.9])
    备战_六道轰雷 = JTemplateMatch(template=['六道觉/备战_六道轰雷.png'], roi=(804, 88, 365, 445), threshold=[0.8])

LOCATORS = JuePrepareUI.locators()

LEGACY = {('六道觉', '力量强化0'): '力量强化0',
 ('六道觉', '力量强化1'): '力量强化1',
 ('六道觉', '力量强化2'): '力量强化2',
 ('六道觉', '力量强化3'): '力量强化3',
 ('六道觉', '力量强化4'): '力量强化4',
 ('六道觉', '力量强化5'): '力量强化5',
 ('六道觉', '备战_六道轰雷'): '备战_六道轰雷',
 ('六道觉', '备战按钮'): '备战按钮',
 ('六道觉', '备战界面'): '备战界面'}

CLICK_AREAS = {'备战界面': (35, 245, 65, 68)}

METADATA = {'力量强化0': {'region': [1042, 127, 1182, 239], 'template': './img/六道觉/力量强化备战.bmp', 'threshold': 0.8},
 '力量强化1': {'region': [1056, 139, 1111, 183], 'template': './img/六道觉/力量强化1.bmp', 'threshold': 0.9},
 '力量强化2': {'region': [1056, 139, 1111, 183], 'template': './img/六道觉/力量强化2.bmp', 'threshold': 0.9},
 '力量强化3': {'region': [1056, 139, 1111, 183], 'template': './img/六道觉/力量强化3.bmp', 'threshold': 0.9},
 '力量强化4': {'region': [1056, 139, 1111, 183], 'template': './img/六道觉/力量强化4.bmp', 'threshold': 0.9},
 '力量强化5': {'region': [1056, 139, 1111, 183], 'template': './img/六道觉/力量强化5.bmp', 'threshold': 0.9},
 '备战_六道轰雷': {'region': [804, 88, 1169, 533], 'template': './img/六道觉/备战_六道轰雷.bmp', 'threshold': 0.8},
 '备战按钮': {'region': [0, 550, 1280, 720], 'template': './img/六道觉/备战按钮.bmp', 'threshold': 0.7},
 '备战界面': {'clickRegion': [35, 245, 100, 313],
          'region': [83, 12, 201, 68],
          'template': './img/六道觉/备战界面.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
