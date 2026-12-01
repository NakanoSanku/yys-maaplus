"""御灵副本选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'spirit_selection'
SCREEN_NAME = '御灵副本选择页'
SCENARIO = 'spirit'
SCENARIO_NAME = '御灵'
FIXTURES = ('tests/fixtures/live/spirit_selection/expected.json',)


class SpiritSelectionUI(UI):
    御灵选择界面 = JTemplateMatch(template=['副本/御灵/御灵选择界面.png'], roi=(1140, 596, 132, 117), threshold=[0.8])

LOCATORS = SpiritSelectionUI.locators()

LEGACY = {('御灵', '御灵选择界面'): '御灵选择界面'}

CLICK_AREAS = {}

METADATA = {'御灵选择界面': {'region': [1140, 596, 1272, 713], 'template': './img/副本/御灵/御灵选择界面.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('御灵', '白藏主选择区域'): [412, 107, 620, 414]}

# BEGIN SCREEN CUSTOMIZATIONS

SPIRIT_BOSS_PANELS = {
    '暗神龙': (115, 109, 200, 307),
    '暗白藏主': (412, 107, 208, 307),
    '暗黑豹': (724, 112, 192, 340),
    '暗孔雀': (1031, 106, 185, 300),
}
