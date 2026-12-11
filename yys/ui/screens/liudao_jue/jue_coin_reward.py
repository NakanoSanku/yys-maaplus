"""孔雀国·金币奖励弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    SIX_PATHS_100_COIN_REWARD,
    SIX_PATHS_150_COIN_REWARD,
)

SCREEN_ID = 'jue_coin_reward'
SCREEN_NAME = '孔雀国·金币奖励弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueCoinRewardUI(UI):
    一百奖励 = SIX_PATHS_100_COIN_REWARD
    一百五奖励 = SIX_PATHS_150_COIN_REWARD

LOCATORS = JueCoinRewardUI.locators()

LEGACY = {('六道觉', '一百五奖励'): '一百五奖励', ('六道觉', '一百奖励'): '一百奖励'}

CLICK_AREAS = {'一百五奖励': (923, 274, 299, 311), '一百奖励': (923, 274, 299, 311)}
