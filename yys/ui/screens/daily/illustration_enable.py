"""插画启用确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'illustration_enable'
SCREEN_NAME = '插画启用确认弹窗'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()


class IllustrationEnableUI(UI):
    确定启用 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(632, 110, 255, 574), threshold=[0.8])

LOCATORS = IllustrationEnableUI.locators()

LEGACY = {('领取邮箱', '确定启用'): '确定启用'}

CLICK_AREAS = {}

METADATA = {'确定启用': {'region': [632, 110, 887, 684], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
