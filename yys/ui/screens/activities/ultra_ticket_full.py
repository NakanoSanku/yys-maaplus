"""超鬼王门票已满提示。"""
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
