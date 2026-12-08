"""月之海·首领挑战页。"""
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
