"""月之海·通关评分页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_result'
SCREEN_NAME = '月之海·通关评分页'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoResultUI(UI):
    结算获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(492, 31, 298, 663), threshold=[0.8])
    六道评分极 = JTemplateMatch(template=['六道觉/六道评分极.png'], roi=(61, 83, 255, 263), threshold=[0.8])
    imageTemplates_六道通关结算 = JTemplateMatch(template=['结算/六道通关结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_六道通关结算 = JTemplateMatch(template=['结算/六道通关结算.png'], roi=(952, 346, 211, 64), threshold=[0.8])

LOCATORS = LiudaoResultUI.locators()

LEGACY = {('六道椒图', '六道评分极'): '六道评分极',
 ('六道椒图', '结算获得奖励'): '结算获得奖励',
 ('结算', 'imageTemplates/六道通关结算'): 'imageTemplates_六道通关结算',
 ('结算', 'settlements/六道通关结算'): 'settlements_六道通关结算'}

CLICK_AREAS = {'结算获得奖励': (998, 291, 264, 249)}

METADATA = {'imageTemplates_六道通关结算': {'template': './img/结算/六道通关结算.bmp'},
 'settlements_六道通关结算': {'region': [952, 346, 1163, 410], 'template': './img/结算/六道通关结算.bmp', 'threshold': 0.8},
 '六道评分极': {'region': [61, 83, 316, 346], 'template': './img/六道觉/六道评分极.bmp', 'threshold': 0.8},
 '结算获得奖励': {'clickRegion': [998, 291, 1262, 540],
            'region': [492, 31, 790, 694],
            'template': './img/结算/获得奖励.bmp',
            'threshold': 0.8}}

SETTLEMENTS = {'settlements_六道通关结算': {'areas': [(1068, 291, 184, 239)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
