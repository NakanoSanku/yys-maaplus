"""孔雀国·首领挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_boss'
SCREEN_NAME = '孔雀国·首领挑战页'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueBossUI(UI):
    首领上锁 = JTemplateMatch(template=['六道觉/首领上锁.png'], roi=(1102, 507, 125, 62), threshold=[0.95])
    首领解锁 = JTemplateMatch(template=['六道觉/首领解锁.png'], roi=(1102, 507, 125, 62), threshold=[0.95])
    首领挑战 = JTemplateMatch(template=['六道觉/首领挑战.png'], roi=(1063, 554, 185, 155), threshold=[0.8])

LOCATORS = JueBossUI.locators()

LEGACY = {('六道觉', '首领上锁'): '首领上锁', ('六道觉', '首领挑战'): '首领挑战', ('六道觉', '首领解锁'): '首领解锁'}

CLICK_AREAS = {}

METADATA = {'首领上锁': {'region': [1102, 507, 1227, 569], 'template': './img/六道觉/首领上锁.bmp', 'threshold': 0.95},
 '首领挑战': {'region': [1063, 554, 1248, 709], 'template': './img/六道觉/首领挑战.bmp', 'threshold': 0.8},
 '首领解锁': {'region': [1102, 507, 1227, 569], 'template': './img/六道觉/首领解锁.bmp', 'threshold': 0.95}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
