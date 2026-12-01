"""邮箱领取聊天挂件后出现的全屏回执。"""

from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'chat_ornament_reward'
SCREEN_NAME = '聊天挂件获得回执'
SCENARIO = 'mail'
SCENARIO_NAME = '邮箱'
FIXTURES = ()

LOCATORS = {}
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class ChatOrnamentRewardUI(UI):
    关闭 = JTemplateMatch(template=['live/own_barrier_cards_close.png'], roi=(1175, 16, 101, 77), threshold=[0.9])
    获得聊天挂件 = JOCR(roi=(5, 613, 376, 72), expected=[r'获得第\s*\d+\s*款聊天挂件'], threshold=0.7)


LOCATORS.update(ChatOrnamentRewardUI.locators())
CLICK_AREAS['获得聊天挂件'] = (1195, 30, 57, 53)
CLOSE_ENTRY = (SCREEN_ID, '获得聊天挂件')


def chat_ornament_visible(tick):
    # Wait for a visible close control before reading the receipt title.
    return bool(tick.match(ChatOrnamentRewardUI.关闭) and tick.match(ChatOrnamentRewardUI.获得聊天挂件))
