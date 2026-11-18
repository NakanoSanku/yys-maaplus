"""百鬼夜行押鬼王页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hyakki_bet'
SCREEN_NAME = '百鬼夜行押鬼王页'
SCENARIO = 'hyakki'
SCENARIO_NAME = '百鬼夜行'
FIXTURES = ()


class HyakkiBetUI(UI):
    百鬼押中 = JTemplateMatch(template=['公用/百鬼押中.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    百鬼开始 = JTemplateMatch(template=['公用/百鬼开始.png'], roi=(1062, 515, 209, 196), threshold=[0.8])

LOCATORS = HyakkiBetUI.locators()

LEGACY = {('准备', '百鬼开始'): '百鬼开始', ('准备', '百鬼押中'): '百鬼押中'}

CLICK_AREAS = {}

METADATA = {'百鬼开始': {'region': [1062, 515, 1271, 711], 'template': './img/公用/百鬼开始.bmp', 'threshold': 0.8},
 '百鬼押中': {'template': './img/公用/百鬼押中.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/hyakki/expected.json',)
