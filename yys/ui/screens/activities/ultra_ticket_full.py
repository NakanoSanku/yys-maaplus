"""超鬼王门票已满提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'ultra_ticket_full'
SCREEN_NAME = '超鬼王门票已满提示'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class UltraTicketFullUI(UI):
    superDemonTicketFull = JTemplateMatch(template=['结算/超鬼王门票满.png'], roi=(1061, 4, 184, 45), threshold=[0.95])

LOCATORS = UltraTicketFullUI.locators()

LEGACY = {('结算', 'superDemonTicketFull'): 'superDemonTicketFull'}

CLICK_AREAS = {}

METADATA = {'superDemonTicketFull': {'region': [1061, 4, 1245, 49],
                          'template': './img/结算/超鬼王门票满.bmp',
                          'threshold': 0.95}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
