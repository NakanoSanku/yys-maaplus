"""Identify the enemy line separately from the five allied formation slots."""
import re

from .decisions import formation, mark_region, merge, onmyoji


def prepared_ally_slot(rows, name):
    """Read a complete row of five nameplates on the team preparation screen."""
    if not name:
        return None
    labels = [(text, x + w / 2, y + h / 2) for text, (x, y, w, h) in rows
              if re.fullmatch(r'[^\W\d_]{2,12}', text)]
    matching = [cy for text, _, cy in labels if text == name]
    if len(matching) != 1:
        return None
    line = sorted((cx, text) for text, cx, cy in labels if abs(cy - matching[0]) <= 20)
    if len(line) == 5 and all(b[0] - a[0] >= 65 for a, b in zip(line, line[1:])):
        return next(i for i, (_, text) in enumerate(line) if text == name)


def enemy_bar_region(boxes, position=2):
    """Use only a separate upper row above a positively detected allied formation."""
    bars = merge(boxes)
    lower = [bar for bar in bars if bar.y >= 264]
    friends = formation(lower, onmyoji(lower))
    if len(friends) < 3:
        return None
    upper = sorted((bar for bar in bars if 60 <= bar.y <= min(b.y for b in friends) - 65),
                   key=lambda bar: bar.x)
    if len(upper) == 1:
        target = upper[0]
    elif len(upper) == 5 and 0 <= position < 5 and max(b.y for b in upper) - min(b.y for b in upper) < 65:
        target = upper[position]
    else:
        return None
    return max(0, min(1240, round(target.x) - 20)), round(target.y) + 25, 40, 35


def ally_bar_region(boxes, position):
    return mark_region([box for box in boxes if box[1] + box[3] / 2 >= 264], position)
