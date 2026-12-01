"""斗技匹配页弹出的胜场奖励，显示在本局结算之后。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

from .duel_match import DuelLobbyUI

SCREEN_ID = 'duel_win_reward'
SCREEN_NAME = '斗技胜场奖励'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()


class DuelWinRewardUI(UI):
    胜场奖励福袋 = JTemplateMatch(template=['live/duel_reward_bag.png'], roi=(469, 417, 322, 218), threshold=[0.89])
    点击屏幕继续 = JTemplateMatch(template=['live/duel_reward_continue.png'], roi=(514, 655, 254, 65), threshold=[0.88])


LOCATORS = DuelWinRewardUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}


def win_reward_open(tick):
    return bool(tick.match(DuelWinRewardUI.胜场奖励福袋)
                and tick.match(DuelLobbyUI.斗技标题))
