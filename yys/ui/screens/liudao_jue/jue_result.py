"""孔雀国·通关评分页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_result'
SCREEN_NAME = '孔雀国·通关评分页'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueResultUI(UI):
    结算获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(492, 31, 298, 663), threshold=[0.8])
    分享界面 = JTemplateMatch(template=['六道觉/分享界面.png'], roi=(1135, 600, 125, 109), threshold=[0.8])
    六道评分极 = JTemplateMatch(template=['六道觉/六道评分极.png'], roi=(61, 83, 255, 263), threshold=[0.8])
    settlements_六道觉通关结算 = JTemplateMatch(template=['六道觉/分享界面.png'], roi=(1135, 600, 125, 109), threshold=[0.8])

LOCATORS = JueResultUI.locators()

LEGACY = {('六道觉', '六道评分极'): '六道评分极',
 ('六道觉', '分享界面'): '分享界面',
 ('六道觉', '结算获得奖励'): '结算获得奖励',
 ('结算', 'settlements/六道觉通关结算'): 'settlements_六道觉通关结算'}

CLICK_AREAS = {'分享界面': (1068, 291, 184, 239), '结算获得奖励': (998, 291, 264, 249)}

SETTLEMENTS = {'settlements_六道觉通关结算': {'areas': [(1068, 291, 184, 239)], 'method': 1}}
