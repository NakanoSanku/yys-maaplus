"""Preset panel geometry and pure interpretation of labels and roster entries."""

import re
from unicodedata import normalize

import numpy as np

from .settings import preset_name
from .step_data import region_box


PRESET_ENTRIES = ('觉醒御魂预设', '个突寮突预设', '御灵预设', '地鬼预设', '探查契灵预设', '活动预设')
EXPLORATION_PRESET_ENTRY = ('explore_map', '队伍预设')
RAID_PRESET_ENTRY = ('raid_target_dialog', '个突寮突预设')
DIGUI_PRESET_ENTRY = ('digui_challenge', '地鬼预设')
YINJIE_PRESET_ENTRY = ('yinjie_challenge', '队伍预设')
YINJIE_PRESET_PANEL = '阴界预设边框'
INVESTIGATION_PRESET_ENTRY = ('qiling_challenge', '探查契灵预设')
CONTRACT_PRESET_ENTRY = ('qiling_challenge', '结契队伍预设')
HERO_EXPERIENCE_PRESET_ENTRY = ('hero_experience_challenge', '队伍预设')
HERO_SKILL_PRESET_ENTRY = ('hero_skill_challenge', '队伍预设')
PRESET_PANELS = {
    RAID_PRESET_ENTRY: '突破',
    DIGUI_PRESET_ENTRY: '地鬼',
    YINJIE_PRESET_ENTRY: '阴界',
    INVESTIGATION_PRESET_ENTRY: '探查',
    CONTRACT_PRESET_ENTRY: '结契',
    HERO_EXPERIENCE_PRESET_ENTRY: '英杰',
    HERO_SKILL_PRESET_ENTRY: '英杰',
}
GROUP_REGIONS = ((417,167,515,206), (418,218,512,253), (417,267,512,308),
                 (416,318,510,355), (416,369,512,405), (417,420,510,457),
                 (417,469,514,507), (418,512,510,532))
TEAM_REGIONS = ((548,168,792,241), (554,263,793,339), (552,359,787,434), (548,454,778,478))
APPLY_REGIONS = ((880,176,893,187), (880,272,893,282), (880,368,894,379), (880,464,893,475))


def offset(region, anchor):
    x, y, width, height = region_box(region)
    return x + anchor[0] - 924, y + anchor[1] - 182, width, height


_ANNOTATED_PRESET = re.compile(r'^\s*\d*\s*【([^】]+)】[^【/／]+$')
_COMPOUND_PRESET = re.compile(r'^\s*\d*\s*【([^】]+)】\s*[/1iIlL|]?\s*【([^】]+)】\s*$')


def _compound_team(text):
    parts = _COMPOUND_PRESET.fullmatch(normalize('NFKC', text))
    return tuple(preset_name(part) for part in parts.groups()) if parts else None


def _preset_text_rows(labels):
    # Some OCR frames split a long title into several blocks on the same line.
    rows = []
    for text, (x, y, width, height) in sorted(labels, key=lambda item: item[1][0]):
        for index, (previous, (left, top, span, tall)) in enumerate(rows):
            if abs(y + height / 2 - top - tall / 2) <= 9 and 0 <= x - left - span <= 28:
                bottom = max(top + tall, y + height)
                top = min(top, y)
                rows[index] = (f'{previous} {text}', (left, top, x + width - left, bottom - top))
                break
        else:
            rows.append((text, (x, y, width, height)))
    return rows


def _preset_matches(labels, name):
    matching = [box for text, box in labels if preset_name(text) == name]
    if not matching:
        # A single bracketed name can also carry a note such as a skill-lock setting.
        matching = [box for text, box in labels
                    if (label := _ANNOTATED_PRESET.fullmatch(text)) and preset_name(label[1]) == name]
    return matching


def _text_band_roi(roi, row_top, row_bottom):
    x, y, width, height = roi
    top = max(y, row_top)
    bottom = min(y + height, row_bottom)
    if bottom - top >= 14:
        return x, top, width, bottom - top


def _catalog_compound_match(groups, group, signature):
    # A slash can read as 1 in another layout. Require a single catalog entry
    # for both complete bracketed names before considering this OCR variant.
    matching = [item for item in groups if isinstance(item, dict)
                and isinstance(item.get('name'), str) and preset_name(item['name']) == preset_name(group)]
    if len(matching) != 1 or not isinstance(teams := matching[0].get('teams'), list):
        return None
    matches = [name for name in teams if isinstance(name, str) and _compound_team(name) == signature]
    return signature if len(matches) == 1 else None


def _catalog_group_order(groups):
    names = tuple(preset_name(group['name']) for group in groups
                  if isinstance(group, dict) and isinstance(group.get('name'), str))
    return names if len(set(names)) == len(groups) and all(names) else ()


def _group_scroll_direction(rows, ranks, target):
    rows = sorted(rows, key=lambda row: row[1][1])
    visible = [rank for text, _ in rows if (rank := ranks.get(preset_name(text))) is not None]
    # Only use a direction when at least two observed groups agree with the saved order.
    if len(visible) < 2 or visible != sorted(set(visible)):
        return None
    if visible[-1] < ranks[target]:
        return False  # The target is below the visible groups.
    if visible[0] > ranks[target]:
        return True


def _row_pixels(frame, x, y, width, height):
    if isinstance(frame, np.ndarray) and frame.ndim == 3 and frame.shape[2] >= 2:
        return frame[y:y + height:3, x:x + width:3, 1].tobytes()


def _numbered_picker_layout(corner, group, team, prefix):
    # The scrollbar moves, and incomplete teams can hide the deploy button.
    # The left-side Yinjie picker has the same row spacing, with a different corner crop.
    dx, dy = corner[0] - 923, corner[1] - (510 if prefix else 512)
    anchor = (924 + dx, 182 + dy)
    group_area = offset(GROUP_REGIONS[group], anchor)
    team_area = offset(TEAM_REGIONS[team], anchor)
    shortcut = '第四队御魂按钮' if team == 3 and not prefix else prefix + '御魂快捷更换'
    return dx, dy, anchor, group_area, team_area, shortcut
