"""活动二阶段挑战页样式二。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'event_phase2_challenge_2'
SCREEN_NAME = '活动二阶段挑战页样式二'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class EventPhase2Challenge2UI(UI):
    活动挑战二 = JCustomRecognition(roi=(703, 306, 577, 414), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/活动挑战二.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})

LOCATORS = EventPhase2Challenge2UI.locators()

LEGACY = {('活动二', '活动挑战二'): '活动挑战二'}
