"""地域鬼王筛选页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'digui_filter'
SCREEN_NAME = '地域鬼王筛选页'
SCENARIO = 'digui'
SCENARIO_NAME = '地域鬼王'
FIXTURES = ()


class DiguiFilterUI(UI):
    筛选 = JTemplateMatch(template=['副本/地域鬼王/筛选.png'], roi=(1075, 7, 116, 112), threshold=[0.8])
    今日挑战 = JTemplateMatch(template=['副本/地域鬼王/今日挑战.png'], roi=(726, 9, 82, 74), threshold=[0.8])
    未选择 = JTemplateMatch(template=['副本/地域鬼王/未选择.png'], roi=(20, 333, 815, 135), threshold=[0.7])
    热门 = JTemplateMatch(template=['副本/地域鬼王/热门.png'], roi=(1161, 196, 90, 164), threshold=[0.8])
    热门一 = JTemplateMatch(template=['副本/地域鬼王/热门一.png'], roi=(1161, 196, 90, 164), threshold=[0.8])

LOCATORS = DiguiFilterUI.locators()

LEGACY = {('地域鬼王', '今日挑战'): '今日挑战',
 ('地域鬼王', '未选择'): '未选择',
 ('地域鬼王', '热门'): '热门',
 ('地域鬼王', '热门一'): '热门一',
 ('地域鬼王', '筛选'): '筛选'}

CLICK_AREAS = {'今日挑战': (47, 376, 56, 50)}

METADATA = {'今日挑战': {'clickRegion': [47, 376, 103, 426],
          'disableGesture': True,
          'region': [726, 9, 808, 83],
          'silent': True,
          'template': './img/副本/地域鬼王/今日挑战.bmp',
          'threshold': 0.8},
 '未选择': {'macMax': 5, 'region': [20, 333, 835, 468], 'template': './img/副本/地域鬼王/未选择.bmp', 'threshold': 0.7},
 '热门': {'region': [1161, 196, 1251, 360], 'template': './img/副本/地域鬼王/热门.bmp', 'threshold': 0.8},
 '热门一': {'region': [1161, 196, 1251, 360], 'template': './img/副本/地域鬼王/热门一.bmp', 'threshold': 0.8},
 '筛选': {'region': [1075, 7, 1191, 119], 'template': './img/副本/地域鬼王/筛选.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/digui_slots/expected.json',)


class DiguiSlotsUI(UI):
    今日挑战栏已展开 = JTemplateMatch(template=['live/digui_daily_slots_open.png'], roi=(163, 431, 88, 27), threshold=[.95])
    第三位需一万声望 = JTemplateMatch(template=['live/digui_third_slot_reputation.png'], roi=(374, 371, 94, 56), threshold=[.95])


LOCATORS.update(DiguiSlotsUI.locators())
