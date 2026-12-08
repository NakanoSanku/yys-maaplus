"""鸣契召唤页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_summon'
SCREEN_NAME = '鸣契召唤页'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ('tests/fixtures/live/qiling/expected.json',)

class QilingSummonUI(UI):
    召唤按钮 = JTemplateMatch(template=['副本/契灵/召唤按钮.png'], roi=(301, 416, 96, 81), threshold=[0.8])
    鸣契召唤 = JTemplateMatch(template=['副本/契灵/鸣契召唤.png'], roi=(617, 618, 117, 45), threshold=[0.8])
    全部召唤 = JTemplateMatch(template=['副本/契灵/全部召唤.png'], roi=(0, 0, 1280, 720), threshold=[0.8])

LOCATORS = QilingSummonUI.locators()

LEGACY = {('契灵', '全部召唤'): '全部召唤', ('契灵', '召唤按钮'): '召唤按钮', ('契灵', '鸣契召唤'): '鸣契召唤'}

CLICK_AREAS = {'鸣契召唤': (552, 622, 183, 40)}

# BEGIN SCREEN CUSTOMIZATIONS

class QilingSummonUI(QilingSummonUI):
    # The max-count control sits next to the quantity, inside the legacy region0.
    全部召唤 = JTemplateMatch(template=['副本/契灵/全部召唤.png'], roi=(721, 497, 141, 126), threshold=[0.8])

LOCATORS = QilingSummonUI.locators()
