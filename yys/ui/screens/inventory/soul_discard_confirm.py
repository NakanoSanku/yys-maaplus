"""御魂弃置确认弹窗。"""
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
