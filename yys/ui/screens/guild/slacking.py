"""The fishing event separates stored rewards from the tokens spent to store them."""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'slacking'
SCREEN_NAME = '惠比寿的摸鱼行动'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/guild_slacking/expected.json',)


class SlackingUI(UI):
    活动标题 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/moyu_title.png'],
                            roi=(409, 3, 467, 83), threshold=[.91])
    福运御守图标 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/moyu_ticket.png'],
                              roi=(1060, 1, 70, 65), threshold=[.91])
    福运御守数量 = JOCR(roi=(1156, 16, 89, 30), only_rec=True, threshold=.83, expected=[r'^\d{1,2}\s*[/／]\s*14$'])
    暂无存储 = JOCR(roi=(545, 376, 180, 41), only_rec=True, threshold=.84,
                  expected=['^暂无(?:存储|储存)奖励$'])
    规则说明 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/moyu_rules.png'],
                            roi=(105, 137, 244, 74), threshold=[.91])
    返回 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/moyu_back.png'],
                        roi=(6, 3, 79, 69), threshold=[.91])
    町中摸鱼入口 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/moyu_town_entry.png'],
                                roi=(63, 225, 148, 64), threshold=[.91])


LOCATORS = SlackingUI.locators()
LEGACY = {}
