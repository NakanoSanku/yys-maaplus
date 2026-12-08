"""对弈竞猜成功提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bet_success'
SCREEN_NAME = '对弈竞猜成功提示'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class BetSuccessUI(UI):
    竞猜成功 = JCustomRecognition(roi=(450, 250, 400, 250), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e1b368', 'points': [[48, -9, '#ebcd93'], [81, 10, '#d49b43'], [177, 11, '#d39840'], [279, 10, '#d49b43']], 'tolerance': 30})
    竞猜下一把 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f2d4a3', 'points': [[-424, -107, '#b7895d'], [522, -107, '#b6865b'], [-561, -495, '#f4e3a2'], [131, -505, '#593716'], [607, 131, '#e1caae']], 'tolerance': 30})

LOCATORS = BetSuccessUI.locators()

LEGACY = {('对弈竞猜', '竞猜下一把'): '竞猜下一把', ('对弈竞猜', '竞猜成功'): '竞猜成功'}
