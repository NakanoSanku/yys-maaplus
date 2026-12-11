"""月之海·通关评分页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    SIX_PATHS_REWARD_TITLE,
    SIX_PATHS_TOP_RATING,
)

SCREEN_ID = 'liudao_result'
SCREEN_NAME = '月之海·通关评分页'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoResultUI(UI):
    结算获得奖励 = SIX_PATHS_REWARD_TITLE
    六道评分极 = SIX_PATHS_TOP_RATING
    imageTemplates_六道通关结算 = JTemplateMatch(template=['结算/六道通关结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_六道通关结算 = JTemplateMatch(template=['结算/六道通关结算.png'], roi=(952, 346, 211, 64), threshold=[0.8])

LOCATORS = LiudaoResultUI.locators()

LEGACY = {('六道椒图', '六道评分极'): '六道评分极',
 ('六道椒图', '结算获得奖励'): '结算获得奖励',
 ('结算', 'imageTemplates/六道通关结算'): 'imageTemplates_六道通关结算',
 ('结算', 'settlements/六道通关结算'): 'settlements_六道通关结算'}

CLICK_AREAS = {'结算获得奖励': (998, 291, 264, 249)}

SETTLEMENTS = {'settlements_六道通关结算': {'areas': [(1068, 291, 184, 239)], 'method': 1}}
