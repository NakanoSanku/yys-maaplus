"""寄养候补确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_wait_confirm'
SCREEN_NAME = '寄养候补确认弹窗'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()


class FosterWaitConfirmUI(UI):
    候补确定 = JTemplateMatch(template=['阴阳寮/寄养/候补确定.png'], roi=(638, 382, 239, 104), threshold=[0.8])

LOCATORS = FosterWaitConfirmUI.locators()

LEGACY = {('寄养', '候补确定'): '候补确定'}

CLICK_AREAS = {}

METADATA = {'候补确定': {'region': [638, 382, 877, 486], 'template': './img/阴阳寮/寄养/候补确定.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
