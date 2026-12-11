"""狭间暗域奖励已满弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    DARK_REWARD_LIMIT_NOTICE,
    TEAM_EXIT_CONFIRM_BUTTON,
)

SCREEN_ID = 'dark_reward_limit'
SCREEN_NAME = '狭间暗域奖励已满弹窗'
SCENARIO = 'dark_domain'
SCENARIO_NAME = '狭间暗域'
FIXTURES = ()

class DarkRewardLimitUI(UI):
    无法获得奖励 = DARK_REWARD_LIMIT_NOTICE
    确定按钮 = TEAM_EXIT_CONFIRM_BUTTON

LOCATORS = DarkRewardLimitUI.locators()

LEGACY = {('狭间暗域', '无法获得奖励'): '无法获得奖励', ('狭间暗域', '确定按钮'): '确定按钮'}

CLICK_AREAS = {'无法获得奖励': (455, 408, 132, 49)}
