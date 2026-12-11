"""突破券已满提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'raid_ticket_full_dialog'
SCREEN_NAME = '突破券已满提示'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()

class RaidTicketFullDialogUI(UI):
    结界挑战券满 = JTemplateMatch(template=['探索/结界挑战券满.png'], roi=(492, 9, 356, 41), threshold=[0.9])
    突破满票 = JTemplateMatch(template=['探索/突破满票.png'], roi=(888, 11, 73, 36), threshold=[0.9])

LOCATORS = RaidTicketFullDialogUI.locators()

LEGACY = {('探索', '突破满票'): '突破满票', ('探索', '结界挑战券满'): '结界挑战券满'}
