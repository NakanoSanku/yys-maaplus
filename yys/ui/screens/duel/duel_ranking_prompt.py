"""斗技首次进入时的定位与排名展示询问。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'duel_ranking_prompt'
SCREEN_NAME = '斗技排名展示询问'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()


class DuelRankingPromptUI(UI):
    排名展示提示 = JTemplateMatch(template=['live/duel_ranking_prompt.png'], roi=(421, 235, 460, 68), threshold=[0.90])
    取消 = JTemplateMatch(template=['live/duel_ranking_cancel.png'], roi=(426, 393, 208, 88), threshold=[0.89])


LOCATORS = DuelRankingPromptUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
