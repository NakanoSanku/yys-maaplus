"""招财纳福胜利页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'fortune_result'
SCREEN_NAME = '招财纳福胜利页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class FortuneResultUI(UI):
    colorPatterns_招财纳福胜利 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fff3c6', 'points': [[6, 10, '#bc8a39'], [3, 16, '#ffcfa8'], [17, 15, '#fed4a9'], [12, 6, '#b79640'], [2, 13, '#ffd3aa'], [12, 7, '#b08f3d'], [15, 0, '#fff9ca'], [16, 4, '#fefac4'], [5, 8, '#ba8936']], 'tolerance': 15})
    settlements_招财纳福胜利 = JCustomRecognition(roi=(40, 18, 1206, 486), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fff3c6', 'points': [[6, 10, '#bc8a39'], [3, 16, '#ffcfa8'], [17, 15, '#fed4a9'], [12, 6, '#b79640'], [2, 13, '#ffd3aa'], [12, 7, '#b08f3d'], [15, 0, '#fff9ca'], [16, 4, '#fefac4'], [5, 8, '#ba8936']], 'tolerance': 15})

LOCATORS = FortuneResultUI.locators()

LEGACY = {('结算', 'colorPatterns/招财纳福胜利'): 'colorPatterns_招财纳福胜利', ('结算', 'settlements/招财纳福胜利'): 'settlements_招财纳福胜利'}

SETTLEMENTS = {'settlements_招财纳福胜利': {'areas': [(978, 222, 211, 274)], 'method': 1}}
