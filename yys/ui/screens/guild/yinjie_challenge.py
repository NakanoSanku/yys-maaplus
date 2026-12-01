"""阴界之门挑战窗口。"""
from maa.pipeline import JCustomRecognition, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'yinjie_challenge'
SCREEN_NAME = '阴界之门挑战窗口'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class YinjieChallengeUI(UI):
    标题 = JTemplateMatch(template=['live/yinjie_challenge_title.png'], roi=(538, 36, 172, 55), threshold=[0.92])
    关闭 = JTemplateMatch(template=['live/yinjie_challenge_close.png'], roi=(1141, 35, 87, 82), threshold=[0.93])
    队伍预设 = JTemplateMatch(template=['live/yinjie_preset_entry.png'], roi=(126, 582, 87, 80), threshold=[0.92])
    挑战 = JCustomRecognition(
        roi=(295, 579, 198, 87), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/yinjie_challenge.png'], 'thresholds': [0.92],
                                  'tolerance': 20, 'samples': 9, 'ratio': 0.67},
    )


def challenge_open(tick):
    return bool(tick.match(YinjieChallengeUI.标题) and tick.match(YinjieChallengeUI.关闭))


LOCATORS = YinjieChallengeUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
