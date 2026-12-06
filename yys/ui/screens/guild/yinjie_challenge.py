"""阴界之门挑战窗口。"""
import re

from maa.pipeline import JCustomRecognition, JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'yinjie_challenge'
SCREEN_NAME = '阴界之门挑战窗口'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()
ROUND_CONFIRMATION = re.compile(r'是否要从\s*(\d+)\s*轮战斗开始进行挑战')


class YinjieChallengeUI(UI):
    标题 = JTemplateMatch(template=['live/yinjie_challenge_title.png'], roi=(538, 36, 172, 55), threshold=[0.92])
    关闭 = JTemplateMatch(template=['live/yinjie_challenge_close.png'], roi=(1141, 35, 87, 82), threshold=[0.93])
    队伍预设 = JTemplateMatch(template=['live/yinjie_preset_entry.png'], roi=(126, 582, 87, 80), threshold=[0.92])
    挑战 = JCustomRecognition(
        roi=(295, 579, 198, 87), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/yinjie_challenge.png'], 'thresholds': [0.92],
                                  'tolerance': 20, 'samples': 9, 'ratio': 0.67},
    )
    开始轮数 = JOCR(roi=(860, 603, 63, 36), only_rec=True, threshold=0.55, expected=[r'^\d{1,2}$'])
    起始轮次提示 = JOCR(roi=(435, 278, 410, 40), only_rec=True, threshold=0.55, expected=[ROUND_CONFIRMATION.pattern])
    起始轮次确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(649, 394, 210, 90), threshold=[0.8])


def challenge_open(tick):
    return bool(tick.match(YinjieChallengeUI.标题) and tick.match(YinjieChallengeUI.关闭))


def selected_round(tick):
    if hit := tick.match(YinjieChallengeUI.开始轮数):
        return int(hit.text)
    return None


def confirmation_round(tick):
    if challenge_open(tick) and (hit := tick.match(YinjieChallengeUI.起始轮次提示)):
        if match := ROUND_CONFIRMATION.search(hit.text or ''):
            return int(match[1])
    return None


LOCATORS = YinjieChallengeUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
