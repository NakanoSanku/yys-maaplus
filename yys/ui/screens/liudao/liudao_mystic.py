"""月之海·神秘之屿技能仿造。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_mystic'
SCREEN_NAME = '月之海·神秘之屿技能仿造'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoMysticUI(UI):
    仿造 = JTemplateMatch(template=['六道椒图/仿造.png'], roi=(848, 49, 102, 43), threshold=[0.8])
    转换 = JTemplateMatch(template=['六道椒图/转换.png'], roi=(848, 49, 102, 43), threshold=[0.8])
    仿造一 = JTemplateMatch(template=['六道椒图/仿造一.png'], roi=(1126, 571, 148, 143), threshold=[0.8])
    仿造柔风 = JTemplateMatch(template=['六道椒图/仿造柔风.png'], roi=(777, 140, 417, 281), threshold=[0.8])
    仿造成功 = JTemplateMatch(template=['live/liudao_mystic_success.png'], roi=(486, 116, 308, 109), threshold=[0.87])

LOCATORS = LiudaoMysticUI.locators()

LEGACY = {('六道椒图', '仿造'): '仿造', ('六道椒图', '仿造一'): '仿造一', ('六道椒图', '仿造柔风'): '仿造柔风', ('六道椒图', '转换'): '转换'}

CLICK_AREAS = {}

METADATA = {'仿造': {'region': [848, 49, 950, 92], 'template': './img/六道椒图/仿造.bmp', 'threshold': 0.8},
 '仿造一': {'region': [1126, 571, 1274, 714], 'template': './img/六道椒图/仿造一.bmp', 'threshold': 0.8},
 '仿造柔风': {'region': [777, 140, 1194, 421], 'template': './img/六道椒图/仿造柔风.bmp', 'threshold': 0.8},
 '转换': {'region': [848, 49, 950, 92], 'template': './img/六道椒图/转换.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
