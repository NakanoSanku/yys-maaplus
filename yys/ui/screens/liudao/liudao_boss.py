"""月之海·首领挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_boss'
SCREEN_NAME = '月之海·首领挑战页'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoBossUI(UI):
    首领界面 = JTemplateMatch(template=['六道椒图/首领界面.png'], roi=(811, 241, 68, 73), threshold=[0.8])
    首领阵容解锁 = JTemplateMatch(template=['六道椒图/首领阵容解锁.png'], roi=(1117, 486, 64, 44), threshold=[0.95])
    首领阵容上锁 = JTemplateMatch(template=['六道椒图/首领阵容上锁.png'], roi=(1117, 486, 64, 44), threshold=[0.95])
    首领挑战 = JTemplateMatch(template=['六道椒图/首领挑战.png'], roi=(1072, 549, 195, 163), threshold=[0.8])

LOCATORS = LiudaoBossUI.locators()

LEGACY = {('六道椒图', '首领挑战'): '首领挑战',
 ('六道椒图', '首领界面'): '首领界面',
 ('六道椒图', '首领阵容上锁'): '首领阵容上锁',
 ('六道椒图', '首领阵容解锁'): '首领阵容解锁'}

CLICK_AREAS = {}

METADATA = {'首领挑战': {'region': [1072, 549, 1267, 712], 'template': './img/六道椒图/首领挑战.bmp', 'threshold': 0.8},
 '首领界面': {'region': [811, 241, 879, 314], 'template': './img/六道椒图/首领界面.bmp', 'threshold': 0.8},
 '首领阵容上锁': {'region': [1117, 486, 1181, 530], 'template': './img/六道椒图/首领阵容上锁.bmp', 'threshold': 0.95},
 '首领阵容解锁': {'region': [1117, 486, 1181, 530], 'template': './img/六道椒图/首领阵容解锁.bmp', 'threshold': 0.95}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
