"""觉醒副本挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ....dungeon_choices import AWAKENING_KIRINS
from ...challenge_tabs import CHALLENGE_TAB_AREAS, selected_challenge_row_params, selected_challenge_tab_params
from ...shared_locators import (
    FIRST_SELECTED_CHALLENGE_TAB,
    FOURTH_SELECTED_CHALLENGE_TAB,
    SECOND_SELECTED_CHALLENGE_TAB,
    SELECTED_CHALLENGE_FLOOR,
    THIRD_SELECTED_CHALLENGE_TAB,
)

SCREEN_ID = 'awakening_challenge'
SCREEN_NAME = '觉醒副本挑战页'
SCENARIO = 'awakening'
SCENARIO_NAME = '觉醒副本'
FIXTURES = ('tests/fixtures/live/awakening/expected.json',)

KIRIN_TABS = dict(zip(AWAKENING_KIRINS, CHALLENGE_TAB_AREAS, strict=True))

class AwakeningChallengeUI(UI):
    觉醒挑战界面 = JTemplateMatch(template=['副本/觉醒副本/觉醒挑战界面.png'], roi=(120, 0, 300, 90), threshold=[0.8])
    觉醒挑战按钮 = JTemplateMatch(template=['副本/觉醒副本/觉醒挑战按钮.png'], roi=(1080, 520, 200, 200), threshold=[0.8])
    觉醒阵容解锁 = JTemplateMatch(template=['副本/御灵/御灵阵容解锁.png'], roi=(665, 620, 95, 100), threshold=[0.8])
    觉醒阵容上锁 = JTemplateMatch(template=['副本/御灵/御灵阵容上锁.png'], roi=(665, 620, 95, 100), threshold=[0.8])
    觉醒界面返回 = JTemplateMatch(template=['副本/御灵/御灵界面返回.png'], roi=(0, 0, 100, 85), threshold=[0.8])
    火麒麟已选 = FIRST_SELECTED_CHALLENGE_TAB
    风麒麟已选 = SECOND_SELECTED_CHALLENGE_TAB
    水麒麟已选 = THIRD_SELECTED_CHALLENGE_TAB
    雷麒麟已选 = FOURTH_SELECTED_CHALLENGE_TAB
    层数列表 = JOCR(roi=(127, 90, 78, 600), expected=['^[壹贰叁肆伍陆柒捌玖拾]层$'], threshold=0.3)
    选中层数色带 = SELECTED_CHALLENGE_FLOOR

LOCATORS = AwakeningChallengeUI.locators()

LEGACY = {('觉醒副本', '觉醒挑战按钮'): '觉醒挑战按钮',
 ('觉醒副本', '觉醒挑战界面'): '觉醒挑战界面',
 ('觉醒副本', '觉醒界面返回'): '觉醒界面返回',
 ('觉醒副本', '觉醒阵容上锁'): '觉醒阵容上锁',
 ('觉醒副本', '觉醒阵容解锁'): '觉醒阵容解锁'}

DATA = {('觉醒副本', '层数列表上拉'): [160, 650, 160, 185, 450],
 ('觉醒副本', '层数列表下拉'): [160, 185, 160, 650, 450],
 ('觉醒副本', '层数底部点击区域'): {'10': [88, 619, 225, 686],
                        '5': [88, 94, 225, 151],
                        '6': [88, 199, 225, 256],
                        '7': [88, 304, 225, 361],
                        '8': [88, 409, 225, 466],
                        '9': [88, 514, 225, 571]},
 ('觉醒副本', '层数顶部点击区域'): {'1': [88, 94, 225, 151],
                        '2': [88, 199, 225, 256],
                        '3': [88, 304, 225, 361],
                        '4': [88, 409, 225, 466],
                        '5': [88, 514, 225, 571],
                        '6': [88, 619, 225, 686]}}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/awakening_title/expected.json',)

LOCATORS['觉醒挑战界面'].roi = (223, 12, 87, 61)
