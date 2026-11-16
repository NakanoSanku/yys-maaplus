"""月之海·金币奖励弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_coin_reward'
SCREEN_NAME = '月之海·金币奖励弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoCoinRewardUI(UI):
    一百奖励 = JTemplateMatch(template=['六道椒图/100奖励.png'], roi=(493, 298, 302, 163), threshold=[0.85])
    一百五奖励 = JTemplateMatch(template=['六道椒图/150奖励.png'], roi=(493, 298, 302, 163), threshold=[0.85])
    六道获得奖励 = JTemplateMatch(template=['六道椒图/六道获得奖励.png'], roi=(550, 657, 171, 27), threshold=[0.8])

LOCATORS = LiudaoCoinRewardUI.locators()

LEGACY = {('六道椒图', '一百五奖励'): '一百五奖励', ('六道椒图', '一百奖励'): '一百奖励', ('六道椒图', '六道获得奖励'): '六道获得奖励'}

CLICK_AREAS = {'一百五奖励': (944, 361, 301, 313), '一百奖励': (944, 361, 301, 313)}

METADATA = {'一百五奖励': {'clickRegion': [944, 361, 1245, 674],
           'region': [493, 298, 795, 461],
           'template': './img/六道椒图/150奖励.bmp',
           'threshold': 0.85},
 '一百奖励': {'clickRegion': [944, 361, 1245, 674],
          'region': [493, 298, 795, 461],
          'template': './img/六道椒图/100奖励.bmp',
          'threshold': 0.85},
 '六道获得奖励': {'region': [550, 657, 721, 684], 'template': './img/六道椒图/六道获得奖励.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
