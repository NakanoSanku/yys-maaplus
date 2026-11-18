"""百鬼夜行投豆画面。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hyakki_throw'
SCREEN_NAME = '百鬼夜行投豆画面'
SCENARIO = 'hyakki'
SCENARIO_NAME = '百鬼夜行'
FIXTURES = ()


class HyakkiThrowUI(UI):
    百鬼无豆 = JTemplateMatch(template=['公用/百鬼无豆.png'], roi=(44, 607, 160, 94), threshold=[0.95])

LOCATORS = HyakkiThrowUI.locators()

LEGACY = {('准备', '百鬼无豆'): '百鬼无豆'}

CLICK_AREAS = {}

METADATA = {'百鬼无豆': {'region': [44, 607, 204, 701], 'template': './img/公用/百鬼无豆.bmp', 'threshold': 0.95}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/hyakki/expected.json',)


class HyakkiHUDUI(UI):
    百鬼豆袋 = JTemplateMatch(template=['live/hyakki_bean_icon.png'], roi=(58, 630, 70, 61), threshold=[0.9])
    百鬼豆数 = JOCR(roi=(117, 642, 54, 34), expected=[r'^[0-9]{1,3}$'], threshold=0.85, only_rec=True)
    百鬼倒计时 = JOCR(roi=(603, 5, 80, 57), expected=[r'^[0-9]{1,2}$'], threshold=0.7, only_rec=True)


LOCATORS.update(HyakkiHUDUI.locators())
