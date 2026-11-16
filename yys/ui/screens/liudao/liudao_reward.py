"""月之海·万相之赐技能奖励。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_reward'
SCREEN_NAME = '月之海·万相之赐技能奖励'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoRewardUI(UI):
    刷新 = JTemplateMatch(template=['六道椒图/刷新.png'], roi=(1158, 593, 111, 114), threshold=[0.8])
    万相之赐 = JTemplateMatch(template=['六道椒图/万相之赐.png'], roi=(1012, 329, 143, 49), threshold=[0.8])
    五级柔风 = JTemplateMatch(template=['六道椒图/五级柔风.png'], roi=(824, 175, 29, 30), threshold=[0.8])
    柔风一 = JTemplateMatch(template=['六道椒图/柔风.png'], roi=(151, 327, 130, 50), threshold=[0.8])
    柔风二 = JTemplateMatch(template=['六道椒图/柔风.png'], roi=(421, 326, 129, 52), threshold=[0.8])
    柔风三 = JTemplateMatch(template=['六道椒图/柔风.png'], roi=(701, 326, 120, 50), threshold=[0.8])
    柔风四 = JTemplateMatch(template=['六道椒图/柔风.png'], roi=(155, 314, 659, 67), threshold=[0.8])

LOCATORS = LiudaoRewardUI.locators()

LEGACY = {('六道椒图', '万相之赐'): '万相之赐',
 ('六道椒图', '五级柔风'): '五级柔风',
 ('六道椒图', '刷新'): '刷新',
 ('六道椒图', '柔风一'): '柔风一',
 ('六道椒图', '柔风三'): '柔风三',
 ('六道椒图', '柔风二'): '柔风二',
 ('六道椒图', '柔风四'): '柔风四'}

CLICK_AREAS = {}

METADATA = {'万相之赐': {'region': [1012, 329, 1155, 378], 'template': './img/六道椒图/万相之赐.bmp', 'threshold': 0.8},
 '五级柔风': {'region': [824, 175, 853, 205], 'template': './img/六道椒图/五级柔风.bmp', 'threshold': 0.8},
 '刷新': {'region': [1158, 593, 1269, 707], 'template': './img/六道椒图/刷新.bmp', 'threshold': 0.8},
 '柔风一': {'region': [151, 327, 281, 377], 'template': './img/六道椒图/柔风.bmp', 'threshold': 0.8},
 '柔风三': {'region': [701, 326, 821, 376], 'template': './img/六道椒图/柔风.bmp', 'threshold': 0.8},
 '柔风二': {'region': [421, 326, 550, 378], 'template': './img/六道椒图/柔风.bmp', 'threshold': 0.8},
 '柔风四': {'region': [155, 314, 814, 381], 'template': './img/六道椒图/柔风.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
