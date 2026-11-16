"""贪吃鬼进食确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'进食确定': {'region': [691, 522, 841, 591], 'template': './img/奉纳御魂/进食确定.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
