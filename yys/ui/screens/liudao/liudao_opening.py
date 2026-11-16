"""月之海·开局剧情。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

METADATA = {'开局柔风': {'clickRegion': [281, 583, 362, 614],
          'region': [253, 322, 384, 383],
          'template': './img/六道椒图/柔风.bmp',
          'threshold': 0.8},
 '开局跳过': {'region': [1079, 11, 1218, 83], 'template': './img/六道椒图/开局跳过.bmp', 'threshold': 0.8},
 '跳过动画': {'region': [1052, 1, 1276, 67], 'template': './img/六道椒图/跳过动画.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
