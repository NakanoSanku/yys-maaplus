"""Legacy gameplay policy, independent of screenshots, clocks and MaaPlus."""
from enum import Enum
from math import floor
import re


def team_ready(role, size, challenge, level_frames, second_empty):
    if role != 'leader' or not challenge:
        return False
    return size == 2 or level_frames >= 2 or not second_empty


def daily_target(requested, available):
    return min(requested, 3) if available > 0 else 0


def choose_digui(cards, selected, rejected, bounty_indices, *, bounty_only=False):
    """cards are (index, challenge_visible, bounty_visible), in source row order."""
    for index, challenge, bounty in cards:
        if index in selected or index in rejected:
            continue
        if bounty_only and not bounty:
            continue
        if not bounty_only and index in bounty_indices:
            continue
        if challenge:
            return index
    return None


def rest_rounds(first, second):
    if not 5 <= first <= 10 or not 5 <= second <= 10:
        raise ValueError('rest samples must be 5..10')
    return floor((first + second) / 2 + .5)  # JS Math.round, not bankers rounding


def rest_range(sample):
    if not 0 <= sample < 1:
        raise ValueError('sample must be [0,1)')
    if sample < .55:
        return 120, 240
    if sample < .9:
        return 241, 380
    return 381, 500


def qiling_map(target):
    names = ('镇墓兽', '火灵', '茨球', '小黑', '针女', '薙魂', '月魔兔', '狐火')
    index = names.index(target)
    return index < 4, index % 4


# 2026-11-13 live: the map shows "×N" under a found 契灵 and "+" (OCR noise such as
# "X", "十", "f") when none was found yet.
_QILING_COUNT = re.compile(r'^[x×X]\s*(\d{1,2})$')


def parse_qiling_count(text):
    """Found-count from the OCR text under a 契灵 portrait; anything else is zero."""
    match = _QILING_COUNT.match((text or '').strip())
    return int(match.group(1)) if match else 0


class QilingMapAction(Enum):
    CONTRACT = 'contract'
    SEARCH = 'search'
    STOP = 'stop'


def qiling_map_action(count, searches, max_searches):
    """Target found -> open its 结契 page; otherwise 探查 until the search budget is used."""
    if count > 0:
        return QilingMapAction.CONTRACT
    if searches < max_searches:
        return QilingMapAction.SEARCH
    return QilingMapAction.STOP
