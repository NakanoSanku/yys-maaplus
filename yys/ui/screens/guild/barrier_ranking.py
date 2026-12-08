"""结界排行榜。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'barrier_ranking'
SCREEN_NAME = '结界排行榜'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()

class BarrierRankingUI(UI):
    排行榜关闭 = JTemplateMatch(template=['阴阳寮/寄养/排行榜关闭.png'], roi=(1054, 150, 79, 73), threshold=[0.8])

LOCATORS = BarrierRankingUI.locators()

LEGACY = {('寄养', '排行榜关闭'): '排行榜关闭'}
