"""御魂奉纳确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'soul_offer_confirm'
SCREEN_NAME = '御魂奉纳确认弹窗'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class SoulOfferConfirmUI(UI):
    对勾 = JTemplateMatch(template=['奉纳御魂/对勾.png'], roi=(79, 231, 472, 476), threshold=[0.8])
    确定 = JTemplateMatch(template=['奉纳御魂/确定.png'], roi=(262, 138, 780, 454), threshold=[0.8])

LOCATORS = SoulOfferConfirmUI.locators()

LEGACY = {('清理御魂', '对勾'): '对勾', ('清理御魂', '确定'): '确定'}

CLICK_AREAS = {}

METADATA = {'对勾': {'region': [79, 231, 551, 707], 'template': './img/奉纳御魂/对勾.bmp', 'threshold': 0.8},
 '确定': {'region': [262, 138, 1042, 592], 'template': './img/奉纳御魂/确定.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
