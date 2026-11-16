"""御魂弃置确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'soul_discard_confirm'
SCREEN_NAME = '御魂弃置确认弹窗'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class SoulDiscardConfirmUI(UI):
    弃置确定 = JTemplateMatch(template=['奉纳御魂/弃置确定.png'], roi=(641, 373, 220, 110), threshold=[0.8])

LOCATORS = SoulDiscardConfirmUI.locators()

LEGACY = {('清理御魂', '弃置确定'): '弃置确定'}

CLICK_AREAS = {}

METADATA = {'弃置确定': {'region': [641, 373, 861, 483], 'template': './img/奉纳御魂/弃置确定.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
