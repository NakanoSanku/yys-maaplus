"""超鬼王结算页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'ultra_result'
SCREEN_NAME = '超鬼王结算页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class UltraResultUI(UI):
    超鬼王结算 = JCustomRecognition(roi=(539, 286, 190, 79), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/超鬼王/超鬼王结算.png'], 'thresholds': [0.8], 'tolerance': 45, 'samples': 9, 'ratio': 0.35})

LOCATORS = UltraResultUI.locators()

LEGACY = {('超鬼王', '超鬼王结算'): '超鬼王结算'}

CLICK_AREAS = {'超鬼王结算': (1024, 189, 200, 289)}
