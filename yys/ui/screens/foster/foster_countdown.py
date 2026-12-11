"""寄养剩余时间弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_countdown'
SCREEN_NAME = '寄养剩余时间弹窗'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()

class FosterCountdownUI(UI):
    剩余时间 = JTemplateMatch(template=['阴阳寮/剩余时间.png'], roi=(458, 382, 351, 74), threshold=[0.85])
    小时 = JTemplateMatch(template=['阴阳寮/小时.png'], roi=(458, 382, 351, 74), threshold=[0.85])
    分钟 = JTemplateMatch(template=['阴阳寮/分钟.png'], roi=(458, 382, 351, 74), threshold=[0.85])
    digit_0 = JTemplateMatch(template=['阴阳寮/0.png'], roi=(583, 405, 174, 33), threshold=[0.9])
    digit_1 = JTemplateMatch(template=['阴阳寮/1.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_2 = JTemplateMatch(template=['阴阳寮/2.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_3 = JTemplateMatch(template=['阴阳寮/3.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_4 = JTemplateMatch(template=['阴阳寮/4.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_5 = JTemplateMatch(template=['阴阳寮/5.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_6 = JTemplateMatch(template=['阴阳寮/6.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_7 = JTemplateMatch(template=['阴阳寮/7.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_8 = JTemplateMatch(template=['阴阳寮/8.png'], roi=(583, 405, 174, 33), threshold=[0.8])
    digit_9 = JTemplateMatch(template=['阴阳寮/9.png'], roi=(583, 405, 174, 33), threshold=[0.9])

LOCATORS = FosterCountdownUI.locators()

LEGACY = {('寄养', 'digit_0'): 'digit_0',
 ('寄养', 'digit_1'): 'digit_1',
 ('寄养', 'digit_2'): 'digit_2',
 ('寄养', 'digit_3'): 'digit_3',
 ('寄养', 'digit_4'): 'digit_4',
 ('寄养', 'digit_5'): 'digit_5',
 ('寄养', 'digit_6'): 'digit_6',
 ('寄养', 'digit_7'): 'digit_7',
 ('寄养', 'digit_8'): 'digit_8',
 ('寄养', 'digit_9'): 'digit_9',
 ('寄养', '分钟'): '分钟',
 ('寄养', '剩余时间'): '剩余时间',
 ('寄养', '小时'): '小时'}

CLICK_AREAS = {'剩余时间': (282, 29, 321, 67)}

DATA = {('寄养', '已寄养通知截图区域'): [432, 111, 849, 598]}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES = ('tests/fixtures/live/foster/expected.json',)

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class FosterCountdownUI(FosterCountdownUI):
    # The portrait's level and experience digits sit immediately above this line.
    foster_time = JOCR(roi=(450, 396, 370, 51), expected=['.*'], threshold=0.85)

LOCATORS = FosterCountdownUI.locators()
