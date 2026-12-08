"""预设阵容：打开预设面板，按组号/队号或名称选中队伍并应用（含御魂）。

旧配置按组号和队号定位。命名配置用画面中的组名和队名定位。
"""
import re
from dataclasses import replace
from functools import lru_cache, partial
from unicodedata import normalize
import numpy as np
from maaplus import CONTINUE, DONE, script
from .logic import explain, preset_observed
from .persistence import Journal, ROSTER_CATALOG_JOURNAL
from .settings import preset_name
from .ui import click, click_any, locator
from .ui.screens.raid.guild_board import RECOVERY_POPUP
from .steps import boxes, now, ocr_rows, region_box, stable, stable_row, wait_for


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


def panel(tick):
    return bool(tick.match(locator('preset', '预设滑块')))


def observe_preset(tick, step):
    state = tick.state.get('preset_application')
    if state is not None:
        state['last_confirmed_at'] = now(tick)
    preset_observed(tick, step)


def preset_area(s, area):
    if not s.tick.click_area(area):
        raise RuntimeError('预设面板点击失败')
    yield CONTINUE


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


@lru_cache(maxsize=256)
def _preset_text_band(key, row_top, row_bottom):
    marker = locator('preset', key)
    x, y, width, height = marker.roi
    top = max(y, row_top)
    bottom = min(y + height, row_bottom)
    if bottom - top >= 14:
        return replace(marker, roi=(x, top, width, bottom - top), only_rec=True)


def preset_label(tick, key, name, *, row_marker=None, hints=(), compound=None):
    labels = _preset_text_rows(ocr_rows(tick.match(locator('preset', key))))
    markers = boxes(tick.match(locator('preset', row_marker))) if row_marker else ()

    def actionable(box):
        return not row_marker or sum(abs(marker[1] - box[1]) <= 19 for marker in markers) == 1

    matching = [box for box in _preset_matches(labels, name) if actionable(box)]
    alternatives = {box for text, box in labels if compound and _compound_team(text) == compound}
    if compound and len(set(matching) | alternatives) > 1:
        return None
    if not matching and isinstance(getattr(tick, 'image', None), np.ndarray):
        # A text-only crop recognises the full name without the list's OCR detection step.
        candidates = [box for _, box in labels if actionable(box)]
        for hint in (*hints, *markers):
            if actionable(hint) and not any(abs(box[1] - hint[1]) <= 19 for box in candidates):
                candidates.append(hint)
        reread = []
        for box in candidates:
            _, y, _, height = box
            band = _preset_text_band(key, y - 8, y + max(height, 32) + 6)
            if band is not None and (hit := tick.match(band)).text:
                current = hit.box or box
                if actionable(current):
                    reread.append((hit.text, current))
        matching = _preset_matches(reread, name)
        if compound:
            variants = [box for text, box in reread if _compound_team(text) == compound]
            if len(set(matching + variants)) > 1:
                return None
            if alternatives:
                original, = alternatives
                matching = [box for box in matching or variants if abs(box[1] - original[1]) <= 19]
    return matching[0] if len(matching) == 1 else None


def preset_row_marker(tick, key, label):
    candidates = boxes(tick.match(locator('preset', key)))
    matching = [box for box in candidates if abs(box[1] - label[1]) <= 19]
    return matching[0] if len(matching) == 1 else None


def selected_preset_label(tick, key, name, edge, panel_key, *, row_marker=None, compound=None):
    if not tick.match(locator('preset', panel_key)):
        return None
    edges = boxes(tick.match(locator('preset', edge)))
    if not edges:
        return None
    label = preset_label(tick, key, name, row_marker=row_marker, hints=edges, compound=compound)
    return label if label and sum(abs(box[1] - label[1]) <= 19 for box in edges) == 1 else None


def _saved_preset_groups():
    try:
        groups = Journal(ROSTER_CATALOG_JOURNAL).read().get('groups', [])
    except (OSError, ValueError):
        return ()
    return groups if isinstance(groups, list) else ()


def catalog_compound_team(group, team):
    # A slash can read as 1 in another layout. Require a single catalog entry
    # for both complete bracketed names before considering this OCR variant.
    signature = _compound_team(team)
    if not signature or not all(signature):
        return None
    matching = [item for item in _saved_preset_groups() if isinstance(item, dict)
                and isinstance(item.get('name'), str) and preset_name(item['name']) == preset_name(group)]
    if len(matching) != 1 or not isinstance(teams := matching[0].get('teams'), list):
        return None
    matches = [name for name in teams if isinstance(name, str) and _compound_team(name) == signature]
    return signature if len(matches) == 1 else None


def saved_preset_group_order():
    groups = _saved_preset_groups()
    names = tuple(preset_name(group['name']) for group in groups
                  if isinstance(group, dict) and isinstance(group.get('name'), str))
    return names if len(set(names)) == len(groups) and all(names) else ()


def preset_group_scroll_direction(tick, key, target, group_order):
    ranks = {name: index for index, name in enumerate(group_order)}
    if target not in ranks:
        return None
    rows = sorted(ocr_rows(tick.match(locator('preset', key))), key=lambda row: row[1][1])
    visible = [rank for text, _ in rows if (rank := ranks.get(preset_name(text))) is not None]
    # Only use a direction when at least two observed groups agree with the saved order.
    if len(visible) < 2 or visible != sorted(set(visible)):
        return None
    if visible[-1] < ranks[target]:
        return False  # The target is below the visible groups.
    if visible[0] > ranks[target]:
        return True


def find_preset_label(s, key, name, *, scrolls, panel_key='预设滑块', row_marker=None, verify_team_top=False,
                      group_order=(), compound=None):
    normalized = preset_name(name)
    marker = locator('preset', panel_key)
    text_marker = locator('preset', key)
    x, y, width, height = text_marker.roi
    column = x + width // 2
    top, bottom = (column, y + 42), (column, y + height - 28)

    def visible_row():
        return preset_label(s.tick, key, normalized, row_marker=row_marker, compound=compound)

    def read_visible_row():
        for attempt in range(3):
            if not s.tick.match(marker):
                raise RuntimeError('选择预设时面板已关闭')
            if label := visible_row():
                return label
            if attempt == 2 or not (ocr_rows(s.tick.match(text_marker)) or (
                row_marker and boxes(s.tick.match(locator('preset', row_marker)))
            )):
                return None
            yield CONTINUE

    def row_pixels(tick):
        frame = tick.image
        if isinstance(frame, np.ndarray) and frame.ndim == 3 and frame.shape[2] >= 2:
            return frame[y:y + height:3, x:x + width:3, 1].tobytes()

    def scroll(toward_top, before):
        s.tick.swipe([top, bottom] if toward_top else [bottom, top], duration=650)
        yield CONTINUE
        if not before:
            yield from s.sleep(550)
            return
        deadline = now(s.tick) + 550
        previous = None
        while now(s.tick) < deadline:
            current = row_pixels(s.tick)
            # Use two fresh, identical text crops only after the swipe changed the list.
            if current and current == previous and current != before and s.tick.match(marker):
                return
            previous = current
            yield CONTINUE

    if group_order is None or group_order:
        if not s.tick.match(marker):
            raise RuntimeError('选择预设时面板已关闭')
        if label := (yield from read_visible_row()):
            return label
        order = saved_preset_group_order() if group_order is None else group_order
        toward_top = preset_group_scroll_direction(s.tick, key, normalized, order)
        if toward_top is not None:
            # Use the hint for one swipe. The regular bidirectional search handles stale or incomplete observations.
            yield from scroll(toward_top, row_pixels(s.tick))

    for toward_top, count in ((True, 4), (False, scrolls)):
        for _ in range(count):
            if label := (yield from read_visible_row()):
                return label
            panel_hit = s.tick.match(marker)
            before = row_pixels(s.tick)
            anchor = panel_hit.box
            if toward_top and verify_team_top and before and anchor and numbered_teams_at_top(s.tick, anchor):
                yield CONTINUE
                panel_hit = s.tick.match(marker)
                if not panel_hit:
                    raise RuntimeError('选择预设时面板已关闭')
                if label := visible_row():
                    return label
                current = row_pixels(s.tick)
                # A stable first badge and unchanged rows prove there is nothing further up.
                if current == before and panel_hit.box == anchor and numbered_teams_at_top(s.tick, anchor):
                    break
                before = current
            yield from scroll(toward_top, before)
    if label := (yield from read_visible_row()):
        return label
    raise RuntimeError(f'未找到预设「{name}」')


def select_preset_group(s, group, *, prefix='', panel_key='预设滑块', group_order=None):
    group_marker = prefix + '选中小组边框'
    group_key = prefix + '预设组名'
    group_label = yield from find_preset_label(s, group_key, group, scrolls=4, panel_key=panel_key,
                                              group_order=group_order)
    if not preset_row_marker(s.tick, group_marker, group_label):
        normalized = preset_name(group)

        yield from preset_area(s, group_label)
        if not (yield from wait_for(s, lambda tick: selected_preset_label(
                tick, group_key, normalized, group_marker, panel_key))):
            raise RuntimeError(f'没有确认已切换到预设组「{group}」')
    observe_preset(s.tick, f'已选中小组「{group}」')


def select_preset_team(s, team, *, prefix='', panel_key='预设滑块', row_marker=None, team_label=None, compound=None):
    team_marker = prefix + '选中队伍边框'
    team_key = prefix + '预设队名'
    if team_label is None:
        team_label = yield from find_preset_label(
            s, team_key, team, scrolls=10, panel_key=panel_key, row_marker=row_marker,
            verify_team_top=panel_key == '预设滑块', compound=compound,
        )
    if not preset_row_marker(s.tick, team_marker, team_label):
        # Press the blank part of the name row, away from the buttons and portraits.
        normalized = preset_name(team)

        def confirmed(tick):
            nonlocal team_label
            label = selected_preset_label(tick, team_key, normalized, team_marker, panel_key,
                                          row_marker=row_marker, compound=compound)
            if label:
                team_label = label
            return label

        x, _, width, _ = locator('preset', team_key).roi
        yield from preset_area(s, (x + width - 20, team_label[1], 20, team_label[3]))
        if not (yield from wait_for(s, confirmed)):
            raise RuntimeError(f'没有确认已选中预设队伍「{team}」')
    observe_preset(s.tick, f'已选中队伍「{team}」')
    return team_label


def choose_named_preset(s, value, *, prefix='', panel_key='预设滑块'):
    group, team = value.split('/', 1)
    yield from select_preset_group(s, group, prefix=prefix, panel_key=panel_key)
    soul_marker = prefix + '御魂快捷更换'
    team_label = yield from select_preset_team(s, team, prefix=prefix, panel_key=panel_key, row_marker=soul_marker,
                                              compound=catalog_compound_team(group, team))
    soul = preset_row_marker(s.tick, soul_marker, team_label)
    if soul is None:
        raise RuntimeError(f'未识别到「{team}」的御魂快捷更换按钮')
    return soul


def preset_anchor(s):
    anchor = yield from stable(s, locator('preset', '预设滑块'))
    if anchor is None:
        raise RuntimeError('预设面板未稳定')
    return anchor


def numbered_teams_at_top(tick, anchor):
    x, y, _, _ = offset(TEAM_REGIONS[0], anchor)
    marker = replace(locator('preset', '首队编号'), roi=(x + 12, y - 5, 34, 34))
    badge = tick.match(marker)
    return bool(badge and badge.box and abs(badge.box[0] - (x + 23)) <= 2 and abs(badge.box[1] - (y + 2)) <= 2)


def choose_standard_numbered_team(s, group, team, corner, *, prefix=''):
    panel_marker = locator('preset', YINJIE_PRESET_PANEL if prefix else '紧凑预设边框')
    # The scrollbar moves, and incomplete teams can hide the deploy button.
    # The left-side Yinjie picker has the same row spacing, with a different corner crop.
    dx, dy = corner[0] - 923, corner[1] - (510 if prefix else 512)
    anchor = (924 + dx, 182 + dy)
    group_area = offset(GROUP_REGIONS[group], anchor)
    team_area = offset(TEAM_REGIONS[team], anchor)
    shortcut = '第四队御魂按钮' if team == 3 and not prefix else prefix + '御魂快捷更换'

    def group_selected(tick):
        return (tick.match(panel_marker).box == corner
                and bool(preset_row_marker(tick, prefix + '选中小组边框', group_area)))

    def at_top(tick):
        if prefix:
            return bool(tick.match(locator('preset', '阴界首队编号')))
        return numbered_teams_at_top(tick, anchor)

    def team_shortcut(tick):
        if group_selected(tick) and at_top(tick):
            return preset_row_marker(tick, shortcut, team_area)

    def selected_shortcut(tick):
        if preset_row_marker(tick, prefix + '选中队伍边框', team_area):
            return team_shortcut(tick)

    group_bottom = 531 if prefix else 680 + dy
    if not s.tick.swipe([(466 + dx, 230 + dy), (466 + dx, group_bottom)], duration=450):
        raise RuntimeError('预设分组列表滑动失败')
    yield CONTINUE
    yield from s.sleep(1200)
    if s.tick.match(panel_marker).box != corner:
        raise RuntimeError('预设分组列表滑动后面板已改变')
    if not group_selected(s.tick):
        x, y, width, height = group_area
        yield from preset_area(s, (x, y + 4, width, height - 6))
        if not (yield from wait_for(s, group_selected, 2500)):
            raise RuntimeError(f'没有确认预设的第 {group + 1} 组')
    observe_preset(s.tick, f'已选中第 {group + 1} 组')

    if not at_top(s.tick):
        team_bottom = 489 if prefix else 654 + dy
        if not s.tick.swipe([(735 + dx, 208 + dy), (735 + dx, team_bottom)], duration=500):
            raise RuntimeError('预设队伍列表滑动失败')
        yield CONTINUE

    ready = (yield from wait_for(s, team_shortcut, 2500)) if prefix else (yield from stable_row(s, team_shortcut, 2500))
    if not ready:
        raise RuntimeError(f'未确认队伍列表首队或第 {team + 1} 队的御魂按钮')
    if not selected_shortcut(s.tick):
        yield from preset_area(s, (734 + dx, team_area[1], 44, 23))
        if not (yield from wait_for(s, selected_shortcut, 2500)):
            raise RuntimeError(f'没有确认预设的第 {team + 1} 队与同排御魂按钮')
    observe_preset(s.tick, f'已选中第 {team + 1} 队')
    return selected_shortcut(s.tick)


def choose_numbered_preset(s, value, *, verify_prefix=''):
    group, team = (int(part) - 1 for part in value.split('-'))
    if verify_prefix == '阴界':
        corner = s.tick.match(locator('preset', YINJIE_PRESET_PANEL)).box
        if not corner:
            raise RuntimeError('未确认阴界之门预设面板边框')
        return (yield from choose_standard_numbered_team(s, group, team, corner, prefix=verify_prefix))
    anchor = yield from preset_anchor(s)
    corner_marker = locator('preset', '紧凑预设边框')
    if not verify_prefix and (abs(anchor[0] - 924) <= 3 or s.tick.match(corner_marker)):
        corner = yield from stable(s, corner_marker, 2500)
        if not corner:
            raise RuntimeError('未确认紧凑预设面板边框')
        return (yield from choose_standard_numbered_team(s, group, team, corner))
    dx, dy = anchor[0] - 924, anchor[1] - 182
    s.tick.swipe([(466 + dx, 230 + dy), (466 + dx, min(710, 680 + dy))], duration=450)
    yield CONTINUE
    yield from s.sleep(1200)
    anchor = yield from preset_anchor(s)
    group_area = offset(GROUP_REGIONS[group], anchor)
    group_marker = verify_prefix + '选中小组边框'
    if not verify_prefix or not preset_row_marker(s.tick, group_marker, group_area):
        yield from preset_area(s, group_area)
        yield from s.sleep(600)

    team_marker = verify_prefix + '选中队伍边框'
    soul_marker = verify_prefix + '御魂快捷更换'
    team_area = offset(TEAM_REGIONS[team], anchor)
    panel_marker = locator('preset', '预设滑块')
    top_row = None

    def group_visible(tick):
        return tick.match(panel_marker).box == anchor and preset_row_marker(tick, group_marker, group_area)

    def ready_row(tick):
        if group_visible(tick) and numbered_teams_at_top(tick, anchor):
            if shortcut := preset_row_marker(tick, soul_marker, team_area):
                return shortcut, bool(preset_row_marker(tick, team_marker, team_area))

    if verify_prefix:
        if not preset_row_marker(s.tick, group_marker, group_area):
            raise RuntimeError(f'没有确认{verify_prefix}预设的第 {group + 1} 组')
        observe_preset(s.tick, f'已选中第 {group + 1} 组')

        # The first badge anchors the rows, including when another team is selected.
        if row := ready_row(s.tick):
            yield CONTINUE
            if ready_row(s.tick) == row:
                top_row = row
            elif not (yield from wait_for(s, group_visible, 600)):
                raise RuntimeError(f'未能重新确认{verify_prefix}预设的第 {group + 1} 组')

    # Reset the team list before using row positions. The panel can open scrolled
    # to the previously deployed team in the middle of the group.
    if top_row is None:
        s.tick.swipe([(735 + dx, 208 + dy), (735 + dx, min(709, 690 + dy))], duration=500)
        yield CONTINUE
        yield from s.sleep(800)
        anchor = yield from preset_anchor(s)
        team_area = offset(TEAM_REGIONS[team], anchor)
    if not verify_prefix:
        yield from preset_area(s, team_area)
        yield from s.sleep(400)
        return offset(APPLY_REGIONS[team], (yield from preset_anchor(s)))

    def selected_soul(tick):
        if top_row is not None:
            return top_row[0] if ready_row(tick) == (top_row[0], True) else None
        if preset_row_marker(tick, team_marker, team_area):
            return preset_row_marker(tick, soul_marker, team_area)

    if top_row is None:
        soul = selected_soul(s.tick)
    else:
        shortcut, selected = top_row
        soul = shortcut if selected else None
    if not soul:
        yield from preset_area(s, team_area)
        yield from wait_for(s, selected_soul, 400)
        soul = selected_soul(s.tick)
    if not soul:
        raise RuntimeError(f'没有确认{verify_prefix}预设的第 {team + 1} 队与同排御魂按钮')
    observe_preset(s.tick, f'已选中第 {team + 1} 队')
    return soul


def soul_state(tick, *, panel_key='预设滑块'):
    if tick.match(locator('preset', '预设御魂未保存')):
        return 'missing'
    if tick.match(locator('preset_confirm', '契灵替换')):
        return 'contract'
    if tick.match(locator('preset_confirm', '更换预设御魂')):
        return 'confirm'
    if tick.match(locator('preset', '预设御魂已使用')):
        return 'applied'
    if (panel_key == '式神录队伍预设' and tick.match(locator('preset', panel_key))
            and tick.match(locator('preset', '式神录装备御魂成功'))):
        return 'applied'
    return ''


def after_soul_confirmation(tick, previous, panel_marker, read_state):
    state = read_state(tick)
    if state != previous:
        return state or ('panel' if tick.match(panel_marker) else '')


def apply_preset_souls(s, soul, value, *, panel_key='预设滑块'):
    marker = locator('preset', panel_key)
    read_state = partial(soul_state, panel_key=panel_key)
    if read_state(s.tick):
        if not (yield from wait_for(s, lambda tick: not read_state(tick), 3500)):
            raise TimeoutError('上一条预设提示仍在屏幕上')
    state = ''
    for confirmations_left in range(3, -1, -1):
        if not state:
            yield from preset_area(s, soul)
            if not (yield from wait_for(s, read_state, 3000)):
                raise TimeoutError(f'「{value}」御魂更换未出现确认或成功提示')
            state = read_state(s.tick)
        if state == 'applied':
            observe_preset(s.tick, '已识别御魂更换成功提示')
            return
        if state == 'missing':
            raise RuntimeError(f'「{value}」尚未保存全队式神的预设御魂')
        if not confirmations_left:
            break
        observe_preset(s.tick, '已识别契灵替换提示' if state == 'contract' else '已识别御魂更换提示')
        button = '契灵替换确定' if state == 'contract' else '更换确定'
        if not click(s.tick, 'preset_confirm', button):
            raise RuntimeError(f'「{value}」未识别到{button}按钮')
        if state == 'contract':
            explain(s.tick, f'确认替换预设契灵 · {value}')
        yield CONTINUE
        previous = state
        transition = partial(after_soul_confirmation, previous=previous, panel_marker=marker, read_state=read_state)
        if not (yield from wait_for(s, transition, 3500)):
            raise TimeoutError('御魂更换确认后未返回预设面板')
        state = transition(s.tick)
        if state == 'panel':
            # The panel can reappear before a brief success toast. Ignore flashes of the old confirmation.
            yield from wait_for(s, lambda tick: read_state(tick) not in ('', previous), 1800)
            state = read_state(s.tick)
    raise TimeoutError(f'「{value}」未确认预设御魂更换成功')


def close_exploration_preset(s):
    def on_map(tick):
        return (not panel(tick) and tick.match(locator('explore_map', '探索界面'))
                and tick.match(locator('explore_map', '式神录')))

    for _ in range(2):
        if panel(s.tick):
            # A second press on the preset icon reopens the picker. The margin
            # above the monsters dismisses the picker without selecting a target.
            yield from preset_area(s, (300, 145, 10, 10))
        if (yield from wait_for(s, on_map, 2500)):
            return
    raise TimeoutError('探索预设关闭后未确认回到章节地图')


def open_raid_preset(s, panel_open):
    entry = locator(*RAID_PRESET_ENTRY)
    tooltip = locator(*RECOVERY_POPUP)

    def entry_or_panel(tick):
        return panel_open(tick) or tick.match(entry)

    def tooltip_closed(tick):
        return panel_open(tick) or (tick.match(entry) and not tick.match(tooltip))

    for attempt in range(2):
        if not (yield from wait_for(s, entry_or_panel)):
            if not attempt:
                raise TimeoutError(f'未识别到 {RAID_PRESET_ENTRY[0]}/{RAID_PRESET_ENTRY[1]}')
            break
        if panel_open(s.tick):
            return
        if click(s.tick, *RECOVERY_POPUP):
            explain(s.tick, '关闭遮挡队伍预设入口的次数恢复提示')
            yield CONTINUE
            if not (yield from wait_for(s, tooltip_closed, 2500)):
                raise TimeoutError('次数恢复提示未关闭，未点击队伍预设入口')
            if panel_open(s.tick):
                return
        if attempt:
            explain(s.tick, '点击后仍在突破棋盘，重试一次队伍预设入口')
        click(s.tick, *RAID_PRESET_ENTRY)
        yield CONTINUE
        if (yield from wait_for(s, panel_open)):
            return
    if not panel_open(s.tick):
        raise TimeoutError('点击后未打开队伍预设面板')


def apply(s, value, *, entry=None):
    panel_key = YINJIE_PRESET_PANEL if entry == YINJIE_PRESET_ENTRY else '预设滑块'
    panel_marker = locator('preset', panel_key)

    def panel_open(tick):
        return bool(tick.match(panel_marker))

    if entry == RAID_PRESET_ENTRY:
        yield from open_raid_preset(s, panel_open)
    elif not panel_open(s.tick):
        if entry is not None:
            if not (yield from wait_for(s, lambda tick: tick.match(locator(*entry)))):
                raise TimeoutError(f'未识别到 {entry[0]}/{entry[1]}')
            click(s.tick, *entry)
        elif not click_any(s.tick, '预设阵容', PRESET_ENTRIES):
            raise RuntimeError('未识别到队伍预设入口')
        yield CONTINUE
        if not (yield from wait_for(s, panel_open)):
            raise TimeoutError('点击后未打开队伍预设面板')
    if soul_state(s.tick) in ('confirm', 'contract'):
        raise RuntimeError('进入时已有御魂更换确认，需要核对待处理预设')
    observe_preset(s.tick, '已打开队伍预设面板')
    exploration = entry == EXPLORATION_PRESET_ENTRY
    prefix = '探索' if exploration else ''
    prefix = PRESET_PANELS.get(entry, prefix)
    if entry in PRESET_PANELS and panel_key == '预设滑块':
        slider = locator('preset', prefix + '预设滑块')
        if not (yield from wait_for(s, lambda tick: tick.match(slider), 2500)):
            raise RuntimeError(f'未确认「{prefix}」的预设面板布局')
    if '/' in value:
        soul = yield from choose_named_preset(s, value, prefix=prefix, panel_key=panel_key)
    else:
        verify_row = entry == EXPLORATION_PRESET_ENTRY or (entry in PRESET_PANELS and entry != RAID_PRESET_ENTRY)
        verify_prefix = prefix if verify_row else ''
        soul = yield from choose_numbered_preset(s, value, verify_prefix=verify_prefix)
    yield from apply_preset_souls(s, soul, value, panel_key=panel_key)
    if exploration:
        yield from close_exploration_preset(s)
        explain(s.tick, f'探索预设御魂已确认 · {value}')
        return True
    explain(s.tick, f'已确认预设御魂和阴阳术 · {value}')
    deploy = f'{prefix}出战' if prefix in ('地鬼', '阴界') else '出战'
    if not panel_open(s.tick) or not click(s.tick, 'preset', deploy):
        raise RuntimeError(f'无法让预设「{value}」出战')
    yield CONTINUE
    if not (yield from wait_for(s, lambda tick: tick.match(locator('preset', '预设出战成功')), 2500)):
        raise TimeoutError(f'「{value}」出战后未识别到设置成功')
    if not (yield from wait_for(s, lambda tick: not panel_open(tick), 2500)):
        raise TimeoutError('出战成功后预设面板未关闭')
    explain(s.tick, f'已确认预设队伍出战 · {value}')
    return True


def optional_step(tick, config, *, entry=None):
    if not getattr(config, 'preset_enabled', False):
        return True
    if tick.state.get('recovered_to_home'):
        tick.state.pop('preset_application', None)
    state = tick.state.setdefault('preset_application', {})
    if state.get('done'):
        return True
    if 'script' not in state:
        @script
        def run(s):
            yield from apply(s, config.preset, entry=entry)
            return DONE
        state['script'] = run
    if state['script'](tick) is DONE:
        state['done'] = True
    # Always relinquish the action tick before the caller scans the board.
    return False
