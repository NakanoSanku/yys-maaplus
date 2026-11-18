"""地域鬼王热门列表。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'digui_hot_list'
SCREEN_NAME = '地域鬼王热门列表'
SCENARIO = 'digui'
SCENARIO_NAME = '地域鬼王'
FIXTURES = ()


_THIRD_RANK_COLORS = {
    'first': '#23b6c3', 'tolerance': 20,
    'points': [[5, -43, '#091019'], [0, -30, '#0d2c36'], [13, -28, '#123641'],
               [14, -17, '#1a7784'], [-14, -9, '#ffcc1e'], [-5, -2, '#30b3be']],
}


class DiguiHotListUI(UI):
    悬赏 = JTemplateMatch(template=['副本/地域鬼王/悬赏.png'], roi=(853, 172, 332, 530), threshold=[0.7])
    地域鬼王挑战 = JCustomRecognition(roi=(842, 184, 340, 513), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/地域鬼王/地域鬼王挑战.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 5, 'ratio': 0.4})
    # Rank three appears on both pages, 266 pixels apart in the card layouts below.
    热门列表上半 = JCustomRecognition(roi=(855, 545, 55, 22), custom_recognition='LegacyMultiColor',
                                    custom_recognition_param=_THIRD_RANK_COLORS)
    热门列表下半 = JCustomRecognition(roi=(855, 279, 55, 22), custom_recognition='LegacyMultiColor',
                                    custom_recognition_param=_THIRD_RANK_COLORS)

LOCATORS = DiguiHotListUI.locators()

LEGACY = {('地域鬼王', '地域鬼王挑战'): '地域鬼王挑战', ('地域鬼王', '悬赏'): '悬赏'}

CLICK_AREAS = {}

METADATA = {'地域鬼王挑战': {'colorMatchRatio': 0.4,
            'colorSampleCount': 5,
            'colorThreshold': 20,
            'disableGesture': True,
            'isColor': True,
            'region': [842, 184, 1182, 697],
            'template': './img/副本/地域鬼王/地域鬼王挑战.bmp',
            'threshold': 0.8},
 '悬赏': {'macMax': 5, 'region': [853, 172, 1185, 702], 'template': './img/副本/地域鬼王/悬赏.bmp', 'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {('地域鬼王', '热门列表滑动区域'): [873, 191, 1160, 668],
 ('地域鬼王', '热门卡片矩阵'): [[{'cardRegion': [863, 211, 1171, 313], 'index': 0},
                       {'cardRegion': [865, 365, 1170, 466], 'index': 1},
                       {'cardRegion': [866, 519, 1170, 621], 'index': 2}],
                      [{'cardRegion': [866, 253, 1171, 357], 'index': 2},
                       {'cardRegion': [867, 408, 1170, 509], 'index': 3},
                       {'cardRegion': [864, 563, 1171, 664], 'index': 4}]]}

# BEGIN SCREEN CUSTOMIZATIONS


from copy import deepcopy

CARDS = DATA['地域鬼王', '热门卡片矩阵']
_cards = {}
for page, cards in enumerate(CARDS):
    for card in cards:
        for kind, key in (('challenge', '地域鬼王挑战'), ('bounty', '悬赏')):
            marker = deepcopy(getattr(DiguiHotListUI, key))
            x, y, right, bottom = card['cardRegion']
            marker.roi = (x, y, right-x, bottom-y)
            _cards[f'{kind}_{page}_{card["index"]}'] = marker
DiguiUI = type('DiguiUI', (UI,), _cards)
LOCATORS.update({f'card_{key}':value for key,value in DiguiUI.locators().items()})
