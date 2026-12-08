"""超鬼王挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'ultra_challenge'
SCREEN_NAME = '超鬼王挑战页'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class UltraChallengeUI(UI):
    挑战 = JCustomRecognition(roi=(1076, 535, 189, 178), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/超鬼王/挑战.png'], 'thresholds': [0.8], 'tolerance': 45, 'samples': 9, 'ratio': 0.35})
    召唤鬼王 = JCustomRecognition(roi=(1076, 535, 189, 178), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['活动/超鬼王/召唤鬼王.png'], 'thresholds': [0.8], 'tolerance': 45, 'samples': 9, 'ratio': 0.35})

LOCATORS = UltraChallengeUI.locators()

LEGACY = {('超鬼王', '召唤鬼王'): '召唤鬼王', ('超鬼王', '挑战'): '挑战'}

# BEGIN SCREEN CUSTOMIZATIONS

def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
