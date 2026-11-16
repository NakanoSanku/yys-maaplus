"""超鬼王疲劳已满提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'ultra_fatigue'
SCREEN_NAME = '超鬼王疲劳已满提示'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class UltraFatigueUI(UI):
    疲劳满 = JTemplateMatch(template=['活动/超鬼王/疲劳满.png'], roi=(557, 335, 125, 67), threshold=[0.8])

LOCATORS = UltraFatigueUI.locators()

LEGACY = {('超鬼王', '疲劳满'): '疲劳满'}

CLICK_AREAS = {'疲劳满': (911, 178, 43, 34)}

METADATA = {'疲劳满': {'clickRegion': [911, 178, 954, 212],
         'region': [557, 335, 682, 402],
         'template': './img/活动/超鬼王/疲劳满.bmp',
         'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
