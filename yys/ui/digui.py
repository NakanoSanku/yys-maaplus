"""Legacy hot-list card ROIs. UNVERIFIED: no curated regional-boss screenshot."""
from copy import deepcopy
from maaplus import UI
from . import GROUPS, locator
from ..steps.observed import region_box

CARDS = GROUPS['地域鬼王'].DATA['热门卡片矩阵']
_definitions = {}
for page, cards in enumerate(CARDS):
    for card in cards:
        for kind, key in (('challenge', '地域鬼王挑战'), ('bounty', '悬赏')):
            marker = deepcopy(locator('地域鬼王', key))
            marker.roi = region_box(card['cardRegion'])
            _definitions[f'{kind}_{page}_{card["index"]}'] = marker
DiguiUI = type('DiguiUI', (UI,), _definitions)


def marker(kind, page, index):
    return getattr(DiguiUI, f'{kind}_{page}_{index}')
