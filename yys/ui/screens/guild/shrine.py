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

FIXTURES += ('tests/fixtures/live/merit_shop/expected.json',)


class ShrineEntranceUI(UI):
    功勋商店卡片 = JCustomRecognition(
        roi=(637, 388, 240, 210), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['一键每日/每周商店/神社功勋商品入口.png'],
                                  'thresholds': [0.9], 'tolerance': 14, 'samples': 25, 'ratio': 0.84},
    )
    道馆卡片 = JOCR(roi=(437, 159, 147, 69), expected=['^道馆$'], threshold=.76)
    # Live 2026-12-06 12:09: the card art sparkles, so only 18/25 colour samples of
    # 功勋商店卡片 agreed (needs 21) and SHRINE went undetected; the title text is steady.
    功勋商店标题 = JOCR(roi=(668, 418, 170, 48), expected=['^功勋商店$'], threshold=.76)


LOCATORS.update(ShrineEntranceUI.locators())
