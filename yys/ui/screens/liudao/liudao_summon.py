"""月之海·唤息召唤确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_summon'
SCREEN_NAME = '月之海·唤息召唤确认弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoSummonUI(UI):
    召唤 = JTemplateMatch(template=['六道椒图/召唤.png'], roi=(620, 274, 147, 78), threshold=[0.7])

LOCATORS = LiudaoSummonUI.locators()

LEGACY = {('六道椒图', '召唤'): '召唤'}

CLICK_AREAS = {}

METADATA = {'召唤': {'region': [620, 274, 767, 352], 'template': './img/六道椒图/召唤.bmp', 'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
