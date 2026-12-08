"""贪吃鬼进食确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'glutton_confirm'
SCREEN_NAME = '贪吃鬼进食确认弹窗'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()

class GluttonConfirmUI(UI):
    进食确定 = JTemplateMatch(template=['奉纳御魂/进食确定.png'], roi=(691, 522, 150, 69), threshold=[0.8])

LOCATORS = GluttonConfirmUI.locators()

LEGACY = {('清理御魂', '进食确定'): '进食确定'}
