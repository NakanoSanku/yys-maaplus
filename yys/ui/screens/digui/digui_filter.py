"""地域鬼王筛选页。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'digui_filter'
SCREEN_NAME = '地域鬼王筛选页'
SCENARIO = 'digui'
SCENARIO_NAME = '地域鬼王'
FIXTURES = ('tests/fixtures/live/digui_map/expected.json',)

class DiguiFilterUI(UI):
    筛选 = JTemplateMatch(template=['副本/地域鬼王/筛选.png'], roi=(1075, 7, 116, 112), threshold=[0.8])
    今日挑战 = JTemplateMatch(template=['live/wave5_digui_daily_challenge.png'],
                         roi=(11, 340, 143, 122), threshold=[.87])
    未选择 = JTemplateMatch(template=['副本/地域鬼王/未选择.png'], roi=(20, 333, 815, 135), threshold=[0.7])
    热门 = JTemplateMatch(template=['副本/地域鬼王/热门.png'], roi=(1161, 196, 90, 164), threshold=[0.8])
    热门一 = JTemplateMatch(template=['副本/地域鬼王/热门一.png'], roi=(1161, 196, 90, 164), threshold=[0.8])
    热门抽屉标题 = JTemplateMatch(template=['live/wave5_digui_hot_drawer_header.png'],
                           roi=(917, 111, 198, 68), threshold=[.9])
    地图返回 = JTemplateMatch(template=['live/wave5_digui_map_back.png', '副本/地域鬼王/返回庭院.png'],
                         roi=(6, 4, 128, 80), threshold=[.88, .78])

LOCATORS = DiguiFilterUI.locators()

LEGACY = {('地域鬼王', '今日挑战'): '今日挑战',
 ('地域鬼王', '未选择'): '未选择',
 ('地域鬼王', '热门'): '热门',
 ('地域鬼王', '热门一'): '热门一',
 ('地域鬼王', '筛选'): '筛选'}

CLICK_AREAS = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/digui_slots/expected.json',)

class DiguiSlotsUI(UI):
    今日挑战栏已展开 = JTemplateMatch(template=['live/digui_daily_slots_open.png'], roi=(163, 431, 88, 27), threshold=[.95])
    第三位需一万声望 = JTemplateMatch(template=['live/digui_third_slot_reputation.png'], roi=(374, 371, 94, 56), threshold=[.95])

LOCATORS.update(DiguiSlotsUI.locators())
