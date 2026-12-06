"""横屏聊天面板的识别与收起箭头。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI


SCREEN_ID = 'chat_panel'
SCREEN_NAME = '聊天面板'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ('tests/fixtures/live/yinjie_chat/expected.json',)


class ChatPanelUI(UI):
    频道系统 = JTemplateMatch(template=['live/chat_panel_system.png'], roi=(3, 44, 90, 66), threshold=[0.9])
    频道队伍 = JTemplateMatch(template=['live/chat_panel_team.png'], roi=(3, 639, 88, 65), threshold=[0.9])
    送信 = JTemplateMatch(template=['live/chat_panel_send.png'], roi=(474, 641, 147, 75), threshold=[0.9])
    收起 = JTemplateMatch(template=['live/chat_panel_collapse.png'], roi=(634, 376, 60, 59), threshold=[0.9])


LOCATORS = ChatPanelUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}


def chat_panel_visible(tick):
    return bool(tick.match(ChatPanelUI.送信)
                or (tick.match(ChatPanelUI.频道系统) and tick.match(ChatPanelUI.频道队伍)))
