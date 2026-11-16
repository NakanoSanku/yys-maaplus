"""孔雀国·通关评分页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

METADATA = {'settlements_六道觉通关结算': {'region': [1135, 600, 1260, 709],
                         'template': './img/六道觉/分享界面.bmp',
                         'threshold': 0.8},
 '六道评分极': {'region': [61, 83, 316, 346], 'template': './img/六道觉/六道评分极.bmp', 'threshold': 0.8},
 '分享界面': {'clickRegion': [1068, 291, 1252, 530],
          'region': [1135, 600, 1260, 709],
          'template': './img/六道觉/分享界面.bmp',
          'threshold': 0.8},
 '结算获得奖励': {'clickRegion': [998, 291, 1262, 540],
            'region': [492, 31, 790, 694],
            'template': './img/结算/获得奖励.bmp',
            'threshold': 0.8}}

SETTLEMENTS = {'settlements_六道觉通关结算': {'areas': [(1068, 291, 184, 239)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
