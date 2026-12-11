"""庭院事务一键完成确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'agency_confirm'
SCREEN_NAME = '庭院事务一键完成确认弹窗'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()

class AgencyConfirmUI(UI):
    一键完成取消 = JCustomRecognition(roi=(433, 363, 227, 127), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e77558', 'points': [[21, 40, '#df6851'], [20, 37, '#df6851'], [35, 25, '#452f28'], [28, 38, '#df6851'], [31, 20, '#ce624c'], [89, 5, '#df6851'], [69, 16, '#c25d49'], [9, 34, '#df6851'], [98, 3, '#df6851']], 'tolerance': 15})

LOCATORS = AgencyConfirmUI.locators()

LEGACY = {('庭院事务', '一键完成取消'): '一键完成取消'}
