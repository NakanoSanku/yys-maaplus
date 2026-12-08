"""孔雀国·金币奖励弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_coin_reward'
SCREEN_NAME = '孔雀国·金币奖励弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueCoinRewardUI(UI):
    一百奖励 = JTemplateMatch(template=['六道椒图/100奖励.png'], roi=(493, 298, 302, 163), threshold=[0.85])
    一百五奖励 = JTemplateMatch(template=['六道椒图/150奖励.png'], roi=(493, 298, 302, 163), threshold=[0.85])

LOCATORS = JueCoinRewardUI.locators()

LEGACY = {('六道觉', '一百五奖励'): '一百五奖励', ('六道觉', '一百奖励'): '一百奖励'}

CLICK_AREAS = {'一百五奖励': (923, 274, 299, 311), '一百奖励': (923, 274, 299, 311)}
