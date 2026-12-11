"""月之海·金币奖励弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    SIX_PATHS_100_COIN_REWARD,
    SIX_PATHS_150_COIN_REWARD,
)

SCREEN_ID = 'liudao_coin_reward'
SCREEN_NAME = '月之海·金币奖励弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoCoinRewardUI(UI):
    一百奖励 = SIX_PATHS_100_COIN_REWARD
    一百五奖励 = SIX_PATHS_150_COIN_REWARD
    六道获得奖励 = JTemplateMatch(template=['六道椒图/六道获得奖励.png'], roi=(550, 657, 171, 27), threshold=[0.8])

LOCATORS = LiudaoCoinRewardUI.locators()

LEGACY = {('六道椒图', '一百五奖励'): '一百五奖励', ('六道椒图', '一百奖励'): '一百奖励', ('六道椒图', '六道获得奖励'): '六道获得奖励'}

CLICK_AREAS = {'一百五奖励': (944, 361, 301, 313), '一百奖励': (944, 361, 301, 313)}
