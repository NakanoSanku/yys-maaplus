"""体力食盒弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'stamina_box'
SCREEN_NAME = '体力食盒弹窗'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class StaminaBoxUI(UI):
    体力盒领取 = JTemplateMatch(template=['阴阳寮/寄养/取出.png'], roi=(515, 466, 270, 138), threshold=[0.8])

LOCATORS = StaminaBoxUI.locators()

LEGACY = {('寄养', '体力盒领取'): '体力盒领取'}

CLICK_AREAS = {}

METADATA = {'体力盒领取': {'region': [515, 466, 785, 604], 'template': './img/阴阳寮/寄养/取出.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
