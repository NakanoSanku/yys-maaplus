"""契灵之境的优先搜索设置与规则说明。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'qiling_search_settings'
SCREEN_NAME = '契灵搜索设置'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ('tests/fixtures/live/qiling_search_settings/expected.json',)


class QilingSearchSettingsUI(UI):
    搜索设置标题 = JTemplateMatch(template=['live/qiling_search_settings_title.png'],
                               roi=(508, 108, 265, 88), threshold=[0.88])
    搜索设置取消 = JTemplateMatch(template=['live/qiling_search_settings_cancel.png'],
                               roi=(479, 431, 146, 76), threshold=[0.88])
    搜索规则标题 = JTemplateMatch(template=['live/qiling_search_rules.png'],
                               roi=(216, 303, 140, 65), threshold=[0.9])


LOCATORS = QilingSearchSettingsUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}


def search_settings_open(tick):
    return bool(tick.match(QilingSearchSettingsUI.搜索设置标题)
                and tick.match(QilingSearchSettingsUI.搜索设置取消))
