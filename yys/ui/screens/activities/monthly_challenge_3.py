"""月活动挑战页样式三。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'monthly_challenge_3'
SCREEN_NAME = '月活动挑战页样式三'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class MonthlyChallenge3UI(UI):
    活动挑战三 = JTemplateMatch(template=['活动/活动挑战三.png'], roi=(893, 405, 387, 315), threshold=[0.8])
    阵容解锁二 = JCustomRecognition(roi=(503, 345, 761, 366), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/阵容解锁二.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    阵容上锁二 = JCustomRecognition(roi=(503, 345, 761, 366), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/阵容上锁二.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})

LOCATORS = MonthlyChallenge3UI.locators()

LEGACY = {('活动', '活动挑战三'): '活动挑战三', ('活动', '阵容上锁二'): '阵容上锁二', ('活动', '阵容解锁二'): '阵容解锁二'}
