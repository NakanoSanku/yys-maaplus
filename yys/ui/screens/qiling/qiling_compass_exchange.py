"""通过契灵式盘余量提示打开的万象式盘兑换面板。"""

from maa.pipeline import JOCR
from maaplus import UI

SCREEN_ID = 'qiling_compass_exchange'
SCREEN_NAME = '万象式盘兑换面板'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ()

LOCATORS = {}
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class QilingCompassExchangeUI(UI):
    万象式盘标题 = JOCR(roi=(564, 113, 153, 44), expected=['^万象式盘$'], threshold=0.75)


LOCATORS.update(QilingCompassExchangeUI.locators())
CLICK_AREAS['关闭面板背景'] = (908, 318, 34, 32)
