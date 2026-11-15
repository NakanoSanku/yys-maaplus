"""Blood-bar formation geometry from 血条标记.js, in normalized 1280×720 space."""
from dataclasses import dataclass
from itertools import combinations
from statistics import median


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
