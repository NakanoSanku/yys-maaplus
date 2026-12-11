"""月之海·开局剧情。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_opening'
SCREEN_NAME = '月之海·开局剧情'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoOpeningUI(UI):
    开局跳过 = JTemplateMatch(template=['六道椒图/开局跳过.png'], roi=(1079, 11, 139, 72), threshold=[0.8])
    跳过动画 = JTemplateMatch(template=['六道椒图/跳过动画.png'], roi=(1052, 1, 224, 66), threshold=[0.8])
    开局柔风 = JTemplateMatch(template=['六道椒图/柔风.png'], roi=(253, 322, 131, 61), threshold=[0.8])

LOCATORS = LiudaoOpeningUI.locators()

LEGACY = {('六道椒图', '开局柔风'): '开局柔风', ('六道椒图', '开局跳过'): '开局跳过', ('六道椒图', '跳过动画'): '跳过动画'}

CLICK_AREAS = {'开局柔风': (281, 583, 81, 31)}
