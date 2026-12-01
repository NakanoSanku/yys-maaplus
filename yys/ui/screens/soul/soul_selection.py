"""御魂副本选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'soul_selection'
SCREEN_NAME = '御魂副本选择页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ('tests/fixtures/live/soul_selection/expected.json',)


class SoulSelectionUI(UI):
    御魂选择界面 = JTemplateMatch(template=['副本/业原火/御魂选择界面.png'], roi=(1151, 604, 114, 110), threshold=[0.8])

LOCATORS = SoulSelectionUI.locators()

LEGACY = {('业原火', '御魂选择界面'): '御魂选择界面'}

CLICK_AREAS = {'御魂选择界面': (426, 133, 175, 247)}

METADATA = {'御魂选择界面': {'clickRegion': [426, 133, 601, 380],
            'disableGesture': True,
            'region': [1151, 604, 1265, 714],
            'template': './img/副本/业原火/御魂选择界面.bmp',
            'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

OROCHI_CARD_AREA = (160, 192, 108, 115)


class SoulSelectionUI(SoulSelectionUI):
    虚无大蛇开启 = JOCR(roi=(310, 420, 680, 176), expected=['^虚无大蛇开启$'], threshold=0.9, only_rec=True)
    御魂页标题 = JTemplateMatch(template=['副本/业原火/御魂页标题.png'], roi=(144, 10, 87, 54), threshold=[0.91])
    业原火页签 = JOCR(roi=(25, 260, 42, 115), expected=['^业原火$'], threshold=0.9)


LOCATORS = SoulSelectionUI.locators()
