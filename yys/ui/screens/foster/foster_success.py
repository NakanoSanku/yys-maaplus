"""寄养成功提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_success'
SCREEN_NAME = '寄养成功提示'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()


class FosterSuccessUI(UI):
    寄养成功_友 = JTemplateMatch(template=['阴阳寮/寄养/寄养成功_友.png'], roi=(954, 39, 317, 128), threshold=[0.8])

LOCATORS = FosterSuccessUI.locators()

LEGACY = {('寄养', '寄养成功_友'): '寄养成功_友'}

CLICK_AREAS = {}

METADATA = {'寄养成功_友': {'region': [954, 39, 1271, 167], 'template': './img/阴阳寮/寄养/寄养成功_友.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
