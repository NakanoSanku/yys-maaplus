"""月之海·万相之赐技能奖励。"""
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
