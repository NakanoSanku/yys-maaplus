"""孔雀国·开局技能选择。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_opening'
SCREEN_NAME = '孔雀国·开局技能选择'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueOpeningUI(UI):
    祈愿之舞 = JTemplateMatch(template=['六道觉/祈愿之舞.png'], roi=(955, 415, 170, 70), threshold=[0.8])

LOCATORS = JueOpeningUI.locators()

LEGACY = {('六道觉', '祈愿之舞'): '祈愿之舞'}

CLICK_AREAS = {'祈愿之舞': (1001, 604, 93, 32)}
