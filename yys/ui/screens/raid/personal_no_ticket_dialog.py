"""突破券不足提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'personal_no_ticket_dialog'
SCREEN_NAME = '突破券不足提示'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()

class PersonalNoTicketDialogUI(UI):
    突破无票 = JTemplateMatch(template=['突破/个人突破/突破无票.png'], roi=(1075, 0, 205, 85), threshold=[0.9])

LOCATORS = PersonalNoTicketDialogUI.locators()

LEGACY = {('个人突破', '突破无票'): '突破无票'}
