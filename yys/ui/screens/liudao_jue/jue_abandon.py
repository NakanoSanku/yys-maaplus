"""孔雀国·放弃前行菜单。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_abandon'
SCREEN_NAME = '孔雀国·放弃前行菜单'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueAbandonUI(UI):
    放弃试炼 = JTemplateMatch(template=['六道觉/放弃试炼.png'], roi=(440, 263, 395, 181), threshold=[0.8])
    放弃前行 = JTemplateMatch(template=['六道椒图/放弃前行.png'], roi=(405, 299, 486, 231), threshold=[0.8])

LOCATORS = JueAbandonUI.locators()

LEGACY = {('六道觉', '放弃前行'): '放弃前行', ('六道觉', '放弃试炼'): '放弃试炼'}
