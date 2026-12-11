"""道馆挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'dojo_challenge'
SCREEN_NAME = '道馆挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()

class DojoChallengeUI(UI):
    道馆挑战 = JCustomRecognition(roi=(1077, 506, 192, 202), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['突破/道馆/道馆挑战.png'], 'thresholds': [0.8], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    馆主 = JTemplateMatch(template=['突破/道馆/馆主.png'], roi=(659, 136, 116, 62), threshold=[0.8])
    队伍预设 = JOCR(roi=(66, 484, 1019, 226), threshold=.86, expected=['^(?:队伍预设|阵容预设)$'])

LOCATORS = DojoChallengeUI.locators()

LEGACY = {('寮突', '道馆挑战'): '道馆挑战', ('寮突', '馆主'): '馆主'}

# BEGIN SCREEN CUSTOMIZATIONS

def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
