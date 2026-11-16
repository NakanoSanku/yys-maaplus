"""灵染试炼挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'spirit_dye_challenge'
SCREEN_NAME = '灵染试炼挑战页'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()


class SpiritDyeChallengeUI(UI):
    灵染试炼 = JTemplateMatch(template=['准备和挑战/灵染试炼.png'], roi=(1000, 500, 280, 220), threshold=[0.8])

LOCATORS = SpiritDyeChallengeUI.locators()

LEGACY = {('单人挑战', '灵染试炼'): '灵染试炼'}

CLICK_AREAS = {}

METADATA = {'灵染试炼': {'region': [1000, 500, 1280, 720], 'template': './img/准备和挑战/灵染试炼.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
