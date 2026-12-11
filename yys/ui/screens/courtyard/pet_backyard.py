"""Backyard placement prompts and the separate pet currency indicator."""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'pet_backyard'
SCREEN_NAME = '宠物后院'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/courtyard_pets/expected.json',)


class PetBackyardUI(UI):
    标题 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_backyard_title.png'],
                        roi=(574, 19, 131, 51), threshold=[.92])
    后院货币图标 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_backyard_currency.png'],
                             roi=(1051, 0, 68, 59), threshold=[.92])
    后院货币数量 = JOCR(roi=(1129, 16, 76, 27), only_rec=True, threshold=.85, expected=[r'^\d{1,7}$'])
    左侧选择食物 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_food_left.png'],
                             roi=(265, 385, 90, 112), threshold=[.93])
    右侧选择食物 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_food_right.png'],
                             roi=(742, 194, 90, 112), threshold=[.93])
    获取食物入口 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_food_store.png'],
                             roi=(1050, 605, 134, 113), threshold=[.92])
    返回小屋 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_backyard_house.png'],
                          roi=(0, 600, 108, 120), threshold=[.91])
    规则说明 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/pet_backyard_rules.png'],
                          roi=(225, 340, 289, 69), threshold=[.94])


def visible(tick):
    return bool(tick.match(PetBackyardUI.标题) and tick.match(PetBackyardUI.后院货币图标)
                and not tick.match(PetBackyardUI.规则说明))


LOCATORS = PetBackyardUI.locators()
LEGACY = {}
