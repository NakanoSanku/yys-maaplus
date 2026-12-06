"""纯判断规则（不碰设备）：副本组队/地鬼/休息、标记位置、探索怪物选择、稳定框判断。"""

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from enum import Enum
from itertools import combinations
from math import floor
from statistics import median

from .dungeon_choices import QILING_HEIAN_TARGETS, QILING_TARGETS


# ── 副本规则 ────────────────────────────────────────────────────

def team_ready(role, size, challenge, level_frames, second_empty):
    if role != 'leader' or not challenge:
        return False
    return size == 2 or level_frames >= 2 or not second_empty


def daily_target(requested, available):
    return min(requested, available, 3)


def choose_digui(indices, challenge_visible, selected, rejected, bounty_indices, *, bounty_only=False):
    """Check each eligible challenge button in row order."""
    for index in indices:
        if index in selected or index in rejected:
            continue
        if (index in bounty_indices) != bounty_only:
            continue
        if challenge_visible(index):
            return index
    return None


def guild_day(current):
    return (current - timedelta(hours=6)).date()


GUILD_TZ = timezone(timedelta(hours=8))


def guild_evening(current):
    return datetime.combine(guild_day(current), time(21), current.tzinfo)


def next_guild_noon(current):
    return datetime.combine(guild_day(current) + timedelta(days=1), time(12), current.tzinfo)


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
    index = QILING_TARGETS.index(target)
    size = len(QILING_HEIAN_TARGETS)
    return index < size, index % size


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


def qiling_map_action(count):
    """Target found -> open its 结契 page; otherwise continue 探查."""
    if count > 0:
        return QilingMapAction.CONTRACT
    return QilingMapAction.SEARCH


# ── 标记规则 ────────────────────────────────────────────────────
# Blood-bar formation geometry from 血条标记.js, in normalized 1280×720 space.

@dataclass
class Bar:
    box: tuple
    count: int = 1
    role: int | None = None

    @property
    def x(self):
        return self.box[0] + self.box[2] / 2

    @property
    def y(self):
        return self.box[1] + self.box[3] / 2

    @property
    def quality(self):
        return (.55 * max(0, 1 - abs(self.box[2] - 102) / 102)
                + .2 * max(0, 1 - abs(self.box[3] - 6) / 12)
                + .25 * min(1, self.count / 2))


def merge(boxes):
    result = []
    for box in sorted(boxes, key=lambda item: (item[1], item[0])):
        candidate = Bar(tuple(box))
        for old in result:
            gap = max(0, max(box[0], old.box[0]) - min(box[0] + box[2], old.box[0] + old.box[2]))
            near = max(6, min(box[2], old.box[2]) * .2)
            duplicate = max(102 * .75, min(box[2], old.box[2]) * 1.1)
            if abs(candidate.y - old.y) <= max(12, max(box[3], old.box[3]) * 2.5) and (
                    gap <= near or abs(candidate.x - old.x) <= duplicate):
                left = min(box[0], old.box[0])
                top = min(box[1], old.box[1])
                right = max(box[0] + box[2], old.box[0] + old.box[2])
                bottom = max(box[1] + box[3], old.box[1] + old.box[3])
                old.box = (left, top, right - left, bottom - top)
                old.count += 1
                break
        else:
            result.append(candidate)
    return result


def onmyoji(entries):
    candidates = []
    if len(entries) < 3:
        return None
    for first, second in combinations(entries, 2):
        dx, dy = abs(first.x - second.x), abs(first.y - second.y)
        lower = first if first.y > second.y else second
        bias = abs(lower.x - 640)
        if dx <= 128 and dy >= 55 and bias <= 230.4:
            candidates.append((dx + bias * .35 - dy * .25 + (1 - lower.quality) * 100, lower))
    if not candidates:
        middle = median(item.y for item in entries)
        for item in entries:
            gap, bias = item.y - middle, abs(item.x - 640)
            if gap >= 55 and bias <= 230.4:
                candidates.append((bias - gap + (1 - item.quality) * 100, item))
    return min(candidates, key=lambda item: item[0])[1] if candidates else None


def formation(entries, anchor):
    players = [item for item in entries if item is not anchor and (anchor is None or 0 < anchor.y - item.y <= 144)]
    if len(players) == 4 and anchor:
        center = min((item for item in players if abs(item.x - anchor.x) <= 102.4),
                     key=lambda item: abs(item.x - anchor.x), default=None)
        left = sorted((item for item in players if item is not center and item.x < anchor.x), key=lambda item: item.x)
        right = sorted((item for item in players if item is not center and item.x > anchor.x), key=lambda item: item.x)
        result = []
        if center is None and len(left) == len(right) == 2:
            y = (anchor.y - 147.6) * .75 + median(item.y for item in players) * .25
            center = Bar((anchor.x - 51, y - 3, 102, 6), 0)
        if center:
            center.role = 2
            result.append(center)
        for pair, roles in ((left, (0, 1)), (right, (3, 4))):
            if len(pair) == 2:
                for item, role in zip(pair, roles):
                    item.role = role
                    result.append(item)
        return result if len(result) >= 3 else []
    candidates = []
    for group in combinations(players, 5):
        ordered = sorted(group, key=lambda item: item.x)
        if any(b.x - a.x < 102 * .72 for a, b in zip(ordered, ordered[1:])):
            continue
        span = ordered[-1].x - ordered[0].x
        bias = abs((ordered[-1].x + ordered[0].x) / 2 - 640)
        mid_y = median(item.y for item in ordered)
        score = span - bias * .35 - sum(abs(item.y - mid_y) for item in ordered) * .12
        score += sum(item.quality for item in ordered) * 30
        candidates.append((score, ordered))
    if not candidates:
        return []
    selected = max(candidates, key=lambda item: item[0])[1]
    for role, item in enumerate(selected):
        item.role = role
    return selected


def mark_region(boxes, position):
    entries = merge(boxes)
    anchor = onmyoji(entries)
    roles = formation(entries, anchor)
    if anchor:
        anchor.role = 5
        roles.append(anchor)
    target = next((item for item in roles if item.role == position), None)
    if target is None:
        return None
    gap, height = (45, 42) if position == 2 else ((82, 58) if position == 5 else (60, 58))
    top = target.box[1] + target.box[3] + gap
    bottom = top + height
    if position != 5:
        for lower in roles:
            if lower.y > target.y and abs(lower.x - target.x) <= 110:
                bottom = min(bottom, lower.box[1] - 12)
    bottom = min(720, max(bottom, top + 12))
    left = max(0, round(target.x - 20))
    return left, max(0, round(top)), min(1280, round(target.x + 20)) - left, round(bottom - top)


# ── 探索找怪规则 ────────────────────────────────────────────────
# Normal (non-YOLO) search policy from 探索核心.js.

class SearchAction(Enum):
    WAIT = 'wait'
    BOSS = 'boss'
    SMALL = 'small'
    CHEST = 'chest'
    SWIPE = 'swipe'
    EXIT = 'exit'


def choose(visible, swipes, *, stable=True):
    if swipes < 0:
        raise ValueError('swipes cannot be negative')
    if not stable:
        return SearchAction.WAIT
    has_target = visible if callable(visible) else lambda name: name in visible
    if has_target('chest'):
        return SearchAction.CHEST
    if has_target('boss'):
        return SearchAction.BOSS
    if has_target('small'):
        return SearchAction.SMALL
    return SearchAction.EXIT if swipes >= 4 else SearchAction.SWIPE


def swipe(tick):
    # Legacy normal-map swipe is deliberately high, away from monsters.
    return tick.swipe([(1120, 160), (400, 160)], duration=470)


STEADY_TOLERANCE_PX = 8


def steady_box(previous, current, tolerance=STEADY_TOLERANCE_PX):
    """First current box whose position matches a box from the previous observation."""
    for box in current:
        for old in previous:
            if abs(box[0] - old[0]) <= tolerance and abs(box[1] - old[1]) <= tolerance:
                return box
    return None
