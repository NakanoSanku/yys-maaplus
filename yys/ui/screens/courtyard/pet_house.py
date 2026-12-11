"""Pet house entry, fixed exits, and independent anchors for the moving gift."""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'pet_house'
SCREEN_NAME = '宠物小屋'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/courtyard_pets/expected.json',)


class PetHouseUI(UI):
    庭院小屋 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_house_entry.png'],
                          roi=(898, 342, 232, 200), threshold=[.91])
    标题 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_house_title.png'],
                        roi=(574, 19, 131, 51), threshold=[.92])
    前往后院 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_house_backyard.png'],
                          roi=(0, 590, 115, 124), threshold=[.91])
    返回 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_return.png'],
                        roi=(26, 13, 63, 62), threshold=[.91])
    蓝色礼物 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_gift_icon.png'],
                          roi=(114, 315, 1026, 235), threshold=[.90])
    礼物露出 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_gift_visible_part.png'],
                          roi=(114, 315, 1026, 235), threshold=[.91])
    赠礼文字 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_gift_text.png'],
                          roi=(158, 317, 1104, 235), threshold=[.91])
    宠物操作牌 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_action_card.png',
                                      'live/calibrated/courtyard_sweep/pet_action_card_overlap.png'],
                            roi=(114, 315, 1095, 260), threshold=[.92, .92])


def visible(tick):
    return bool(tick.match(PetHouseUI.标题) and tick.match(PetHouseUI.前往后院))


LOCATORS = PetHouseUI.locators()
LEGACY = {}
