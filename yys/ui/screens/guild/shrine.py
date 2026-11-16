"""阴阳寮神社页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'shrine'
SCREEN_NAME = '阴阳寮神社页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class ShrineUI(UI):
    功勋商店 = JTemplateMatch(template=['一键每日/每周商店/功勋商店.png'], roi=(1152, 346, 88, 136), threshold=[0.8])

LOCATORS = ShrineUI.locators()

LEGACY = {('每周商店', '功勋商店'): '功勋商店'}

CLICK_AREAS = {'功勋商店': (675, 435, 162, 145)}

METADATA = {'功勋商店': {'clickRegion': [675, 435, 837, 580],
          'disableGesture': True,
          'region': [1152, 346, 1240, 482],
          'template': './img/一键每日/每周商店/功勋商店.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
