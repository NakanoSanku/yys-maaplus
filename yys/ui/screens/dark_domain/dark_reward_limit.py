"""狭间暗域奖励已满弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'dark_reward_limit'
SCREEN_NAME = '狭间暗域奖励已满弹窗'
SCENARIO = 'dark_domain'
SCENARIO_NAME = '狭间暗域'
FIXTURES = ()

class DarkRewardLimitUI(UI):
    无法获得奖励 = JTemplateMatch(template=['狭间暗域/蛇魔次数满.png'], roi=(438, 241, 399, 81), threshold=[0.8])
    确定按钮 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(397, 388, 474, 111), threshold=[0.8])

LOCATORS = DarkRewardLimitUI.locators()

LEGACY = {('狭间暗域', '无法获得奖励'): '无法获得奖励', ('狭间暗域', '确定按钮'): '确定按钮'}

CLICK_AREAS = {'无法获得奖励': (455, 408, 132, 49)}
