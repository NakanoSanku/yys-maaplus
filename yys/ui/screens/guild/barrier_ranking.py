"""结界排行榜。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'排行榜关闭': {'region': [1054, 150, 1133, 223], 'template': './img/阴阳寮/寄养/排行榜关闭.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
