"""阴界之门通关后的邮件奖励结算。"""
from maa.pipeline import JOCR
from maaplus import UI

SCREEN_ID = 'yinjie_result'
SCREEN_NAME = '阴界之门结算'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class YinjieResultUI(UI):
    邮件发送提示 = JOCR(roi=(430, 366, 420, 165), expected=['奖励将通过邮件发送'], threshold=0.68)


LOCATORS = YinjieResultUI.locators()
LEGACY = {}
CLICK_AREAS = {'邮件发送提示': (978, 222, 211, 274)}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
