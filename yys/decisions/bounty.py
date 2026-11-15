"""Card/row association from 悬赏封印.js; boxes are Maa xywh."""
from dataclasses import dataclass


def center(box):
    x, y, width, height = box
    return x + width / 2, y + height / 2


def location(forwards, fragments, secrets):
    for kind, markers in (('fragment', fragments), ('secret', secrets)):
        matched = []
        for marker in markers:
            row = center(marker)[1]
            nearby = [box for box in forwards if abs(center(box)[1] - row) <= 55]
            if nearby:
                matched.append(min(nearby, key=lambda box: abs(center(box)[1] - row)))
        if matched:
            return kind, min(matched, key=lambda box: center(box)[1])
    # Unknown location fallback in Auto.js is intentionally excluded: no blind travel.
    return None


@dataclass(frozen=True)
class BountyCard:
    identity: int
    area: tuple


def discover(rewards, full_progress, *, offset=(-71.5, -384.5, 28.5, -232.5), x_range=(100, 1180)):
    result = []
    for reward in sorted(rewards, key=lambda box: center(box)[0]):
        x, y = center(reward)
        if not x_range[0] <= x <= x_range[1]:
            continue
        if any(abs(center(progress)[0] - x) <= 120 and progress[1] + progress[3] < y
               for progress in full_progress):
            continue
        if any(abs(card.identity - x) < 80 for card in result):
            continue
        left, top = max(0, int(x + offset[0])), max(0, int(y + offset[1]))
        right, bottom = min(1280, int(x + offset[2])), min(720, int(y + offset[3]))
        if right > left and bottom > top:
            result.append(BountyCard(round(x), (left, top, right - left, bottom - top)))
    return result


def may_accept(*, owned, currency, cost):
    # Discovering an owned bounty never means clicking a collaboration invitation.
    return not owned and currency == 'free' and type(cost) is int and cost == 0


def attempt_limit(kind):
    """Source per-target cap; the separate session battle cap still takes priority."""
    if kind == 'fragment':
        return 2
    if kind == 'secret':
        return 6
    raise ValueError('Unknown bounty battle type')
