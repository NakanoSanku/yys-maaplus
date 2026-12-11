"""町中场景中的活动招牌和返回庭院按钮。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'town'
SCREEN_NAME = '町中'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/hyakki/expected.json', 'tests/fixtures/live/town/expected.json')

class TownUI(UI):
    百鬼夜行招牌 = JTemplateMatch(template=['live/town_hyakki_sign.png', 'live/wave4_town_hyakki.png'],
                             roi=(596, 120, 360, 320), threshold=[.88, .88])
    町中返回 = JTemplateMatch(template=['live/town_back.png'], roi=(13, 21, 104, 101), threshold=[0.87])
    町中武馆招牌 = JTemplateMatch(template=['live/town_martial_hall_sign.png'], roi=(279, 300, 108, 205), threshold=[0.88])
    庭院路标 = JTemplateMatch(template=['live/wave4_town_exit.png'], roi=(986, 202, 135, 124), threshold=[.89])
    庭院路标文字 = JOCR(roi=(1018, 232, 74, 77), expected=['^庭院$'], threshold=.78)
    秘卷书童 = JTemplateMatch(template=['live/wave4_town_entrust.png'], roi=(655, 231, 160, 71), threshold=[.89])
    达摩武场 = JTemplateMatch(template=['live/wave4_town_martial.png'], roi=(462, 300, 157, 76), threshold=[.89])
    活动灯笼 = JOCR(roi=(449, 112, 498, 134), expected=['^(?:逢魔之时|狩猎战|斗技|百鬼夜行)$'], threshold=.82)
    斗技灯笼 = JOCR(roi=(752, 142, 52, 65), expected=['^斗技$'], threshold=.79)


def town_home(tick):
    if tick.match(TownUI.町中返回):
        return bool(tick.match(TownUI.百鬼夜行招牌) or tick.match(TownUI.町中武馆招牌))
    if not (tick.match(TownUI.庭院路标) or tick.match(TownUI.庭院路标文字)):
        return False
    return any(tick.match(marker) for marker in (
        TownUI.秘卷书童, TownUI.达摩武场, TownUI.百鬼夜行招牌, TownUI.活动灯笼,
    ))

LOCATORS = TownUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
