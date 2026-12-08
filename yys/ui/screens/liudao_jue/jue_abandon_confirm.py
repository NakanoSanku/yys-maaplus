"""孔雀国·放弃试炼确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_abandon_confirm'
SCREEN_NAME = '孔雀国·放弃试炼确认弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueAbandonConfirmUI(UI):
    放弃弹窗 = JTemplateMatch(template=['六道椒图/放弃弹窗.png'], roi=(430, 223, 415, 166), threshold=[0.8])
    放弃前行确认 = JTemplateMatch(template=['六道椒图/放弃前行确认.png'], roi=(405, 299, 486, 231), threshold=[0.8])

LOCATORS = JueAbandonConfirmUI.locators()

LEGACY = {('六道觉', '放弃前行确认'): '放弃前行确认', ('六道觉', '放弃弹窗'): '放弃弹窗'}
