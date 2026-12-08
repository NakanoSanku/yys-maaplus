"""月之海·放弃前行菜单。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_abandon'
SCREEN_NAME = '月之海·放弃前行菜单'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoAbandonUI(UI):
    放弃前行 = JTemplateMatch(template=['六道椒图/放弃前行.png'], roi=(405, 299, 486, 231), threshold=[0.8])
    放弃试炼 = JTemplateMatch(template=['六道椒图/放弃试炼.png'], roi=(683, 317, 113, 119), threshold=[0.8])

LOCATORS = LiudaoAbandonUI.locators()

LEGACY = {('六道椒图', '放弃前行'): '放弃前行', ('六道椒图', '放弃试炼'): '放弃试炼'}
