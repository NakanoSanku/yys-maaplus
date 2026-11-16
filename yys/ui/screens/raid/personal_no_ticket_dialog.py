"""突破券不足提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'突破无票': {'region': [1075, 0, 1280, 85], 'template': './img/突破/个人突破/突破无票.bmp', 'threshold': 0.9}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
