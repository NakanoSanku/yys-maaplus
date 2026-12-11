"""式神录队伍预设：按编号找到分组和队伍、装配御魂，并在备战页确认出战。秘闻、六道御魂与预设目录共用。"""
from dataclasses import dataclass

import numpy as np
from maaplus import CONTINUE
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

from ..logic import explain
from ..presets import (
    apply_preset_souls, catalog_compound_team, find_preset_label, preset_area, preset_label, preset_row_marker,
    select_preset_group, select_preset_team,
)
from ..settings import preset_name
from ..steps import ocr_rows, stable_row, wait_for
from ..ui import locator
from .common import press

ROSTER = '式神录队伍预设'
READY = '备战预设滑块'


def labeled_rows(tick, marker, key, visible):
    rows = {}
    for text, box in ocr_rows(tick.match(marker)):
        if (label := key(text)) is not None and visible(box):
            rows[label] = None if label in rows else box
    return {label: box for label, box in rows.items() if box is not None}


def same_rows(first, second):
    return (bool(first) and first.keys() == second.keys()
            and all(abs(x - second[key][0]) <= 3 and abs(y - second[key][1]) <= 3
                    for key, (x, y, _, _) in first.items()))


def scroll_rows(s, read, points):
    if not s.tick.swipe(points, duration=520):
        raise RuntimeError('秘闻列表滑动失败')
    previous = {}

    def settled(tick):
        nonlocal previous
        current = read(tick)
        stopped = same_rows(previous, current)
        previous = current
        return stopped

    yield CONTINUE
    return previous if (yield from wait_for(s, settled, 2700)) else {}


def portrait_crop(image, x, y, size):
    radius = size // 2
    return image[y - radius:y + radius, x - radius:x + radius]


def gray_portrait(image, x, y, size):
    crop = portrait_crop(image, x, y, size)
    return np.asarray(Image.fromarray(crop[..., ::-1]).convert('L'), dtype=np.float32)


def normalize_portraits(chips):
    chips = chips - chips.mean(axis=(-2, -1), keepdims=True)
    norm = np.sqrt((chips ** 2).sum(axis=(-2, -1), keepdims=True))
    return chips / np.maximum(norm, 1)


def prepared_team_matcher(preview):
    """Build a reusable check for the five portraits shown in the preset."""
    if len(preview) != 5:
        return lambda _: False

    sizes = (40, 44, 48, 52, 56, 60)
    cores = []
    for portrait in preview:
        for size in sizes:
            center = portrait_crop(portrait, 30, 30, size)
            scaled = Image.fromarray(center).resize((52, 52), Image.Resampling.BILINEAR)
            cores.append(normalize_portraits(portrait_crop(np.asarray(scaled), 26, 26, 24)))
    references = np.stack(cores).reshape(len(cores), -1)

    def matches(actual):
        assignments = {0}
        for y in (315, 396, 479, 560, 643):
            windows = sliding_window_view(gray_portrait(actual, 1191, y, 42), (24, 24))
            normalized = normalize_portraits(windows)
            scores = (normalized.reshape(-1, references.shape[1]) @ references.T).max(axis=0)
            # Keep the original accumulation near the cutoff.
            for index in np.flatnonzero(np.abs(scores - 0.80) <= 1e-4):
                scores[index] = (normalized * cores[index]).sum(axis=(-2, -1)).max()
            candidates = np.flatnonzero((scores.reshape(len(preview), len(sizes)) >= 0.80).any(axis=1))
            # Each slot must match one distinct portrait, regardless of order.
            assignments = {mask | (1 << int(i)) for mask in assignments for i in candidates if not mask & (1 << int(i))}
            if not assignments:
                return False
        return True

    return matches


@dataclass(frozen=True)
class RosterPreset:
    reference: str
    group: str
    team: str
    team_number: int | None = None
    group_order: tuple[str, ...] = ()

    @property
    def ready_badge(self):
        return f'备战第{self.team_number}队编号' if self.team_number is not None else None


def roster_labels(tick, key):
    if not tick.match(locator('preset', ROSTER)):
        return {}
    return labeled_rows(tick, locator('preset', key), lambda text: preset_name(text) or None,
                        lambda box: box[2] >= 12 and box[3] >= 12)


def row_center(box):
    return box[1] + box[3] / 2


def list_displacement(before, after, *, minimum_overlap=2):
    offsets = sorted(row_center(after[key]) - row_center(before[key]) for key in before.keys() & after.keys())
    if len(offsets) < minimum_overlap:
        return None
    median = offsets[len(offsets) // 2]
    agreeing = [offset for offset in offsets if abs(offset - median) <= 4]
    if len(agreeing) >= max(minimum_overlap, len(offsets) // 2 + 1):
        return round(sum(agreeing) / len(agreeing))


def roster_group_at(rows, index):
    # The last group is clipped at the bottom, so use its label center instead of counting OCR results.
    y = 119 + (index - 1) * 70
    matches = [(name, box) for name, box in rows.items() if abs(row_center(box) - y) <= 10]
    return matches[0] if len(matches) == 1 else None


def short_roster_group_list(tick):
    image = tick.image
    if not isinstance(image, np.ndarray):
        return False
    # A full scrollable rail has a parchment row at its lower edge, even when it is partly clipped.
    tail = image[588:622:3, 1096:1238:8, :3]
    return bool(tail.size and np.max(tail) < 150)


def numbered_roster_group(s, number):
    def read(tick):
        return roster_labels(tick, '式神录预设组名')

    if not (yield from wait_for(s, read, 3000)):
        raise RuntimeError('式神录未识别到预设分组')
    top = [(1170, 116), (1170, 580)]
    probe = [(1170, 435), (1170, 352)]
    rows = read(s.tick)
    if roster_group_at(rows, 1) and short_roster_group_list(s.tick):
        yield CONTINUE
        current = read(s.tick)
        at_top = same_rows(rows, current) and short_roster_group_list(s.tick)
        rows = current
    else:
        at_top = False
    if not at_top:
        gestures = (probe, *(top for _ in range(12)))
        if not roster_group_at(rows, 1):
            gestures = (top, *gestures)
        saw_motion = False
        for points in gestures:
            current = yield from scroll_rows(s, read, points)
            moved = list_displacement(rows, current)
            # A stable aligned first row after a further upward reset confirms the endpoint.
            if (points == top and saw_motion and roster_group_at(current, 1)
                    and moved == 0 and same_rows(rows, current)):
                rows = current
                break
            saw_motion |= bool(current and rows and (moved not in (None, 0) or current.keys().isdisjoint(rows)))
            rows = current
        else:
            raise RuntimeError('式神录未确认预设分组已回到顶部')
    target = roster_group_at(rows, number)
    if target is None:
        raise RuntimeError(f'式神录未识别到第 {number} 个预设组')
    group, label = target

    def selected(tick):
        current = read(tick).get(group)
        return current and preset_row_marker(tick, '式神录选中小组边框', current)

    if not selected(s.tick):
        yield from preset_area(s, label)
        if not (yield from wait_for(s, selected, 2500)):
            raise RuntimeError(f'式神录未确认第 {number} 个预设组已选中')
    return group


def roster_soul_button(tick, label):
    return (preset_row_marker(tick, '式神录御魂快捷更换', label)
            or preset_row_marker(tick, '式神录选中御魂快捷更换', label))


def numbered_roster_team(s, number):
    top = locator('preset', '式神录预设列表顶部')

    def read(tick):
        return roster_labels(tick, '式神录预设队名')

    for _ in range(3):
        if s.tick.match(top):
            break
        if not s.tick.swipe([(743, 191), (743, 574)], duration=520):
            raise RuntimeError('式神录预设队伍滑动失败')
        yield CONTINUE
        if (yield from wait_for(s, lambda tick: tick.match(top), 1500)):
            break
    else:
        raise RuntimeError('式神录未确认预设队伍已回到顶部')

    y = 148 + (number - 1) * 150
    if number == 4:
        before = read(s.tick)
        after = yield from scroll_rows(s, read, [(743, 523), (743, 439)])
        moved = list_displacement(before, after, minimum_overlap=1)
        if moved is None or not -120 <= moved <= -15:
            raise RuntimeError('式神录未确认第四队已滚入可见区域')
        y += moved

    def button(tick):
        if tick.match(locator('preset', ROSTER)) and (number == 4 or tick.match(top)):
            candidate = roster_soul_button(tick, (967, y, 50, 36))
            if candidate and abs(candidate[1] - y) <= 10:
                return candidate

    # Tie the recognized name to the verified slot and its actionable gear button.
    soul = yield from stable_row(s, button, 2500)
    labels = ocr_rows(s.tick.match(locator('preset', '式神录预设队名'))) if soul else ()
    row = sorted((box[0], text) for text, box in labels if abs(box[1] - soul[1]) <= 19)
    team = preset_name(''.join(text for _, text in row))
    if not team:
        raise RuntimeError(f'式神录未识别到第 {number} 队及同排御魂按钮')
    return team, soul


def equip_roster_team(s, value):
    team_number = None
    if '/' in value:
        group, team = value.split('/', 1)
        yield from select_preset_group(s, group, prefix='式神录', panel_key=ROSTER)
        label = yield from find_preset_label(s, '式神录预设队名', team, scrolls=10, panel_key=ROSTER,
                                             compound=catalog_compound_team(group, team))
        soul = roster_soul_button(s.tick, label)
        if soul is None:
            raise RuntimeError(f'式神录未识别到「{team}」同排的御魂更换按钮')
    else:
        group_number, team_number = map(int, value.split('-'))
        group = yield from numbered_roster_group(s, group_number)
        team, soul = yield from numbered_roster_team(s, team_number)
    groups = roster_labels(s.tick, '式神录预设组名')
    order = tuple(sorted(groups, key=lambda name: row_center(groups[name])))
    yield from apply_preset_souls(s, soul, value, panel_key=ROSTER)
    return RosterPreset(value, group, team, team_number, order)


def ready_team_label(s, team, badge, *, compound=None):
    label = yield from find_preset_label(s, '备战预设队名', team, scrolls=10, panel_key=READY,
                                         row_marker=badge, compound=compound)
    # Leave room for the crossed swords and the portrait row below the name.
    if label[1] <= 530:
        return label
    if not s.tick.swipe([(533, 587), (533, 437)], duration=520):
        raise RuntimeError(f'秘闻备战无法滚动到「{team}」的完整队伍行')
    yield CONTINUE

    def visible(tick):
        if tick.match(locator('preset', READY)):
            row = preset_label(tick, '备战预设队名', preset_name(team), row_marker=badge, compound=compound)
            if row and row[1] <= 530:
                return row

    label = yield from stable_row(s, visible, 2500)
    if label is None:
        raise RuntimeError(f'秘闻备战未确认「{team}」的完整队伍行')
    return label


def deploy_ready_preset(s, preset, timeout=30_000):
    group, team, badge = preset.group, preset.team, preset.ready_badge
    compound = catalog_compound_team(group, team) if '/' in preset.reference else None
    slider = locator('preset', READY)
    yield from press(s, 'preset', '备战预设灯笼', timeout)
    yield from s.wait(slider, timeout=timeout)
    yield from select_preset_group(s, group, prefix='备战', panel_key=READY, group_order=preset.group_order)
    label = yield from ready_team_label(s, team, badge, compound=compound)
    label = yield from select_preset_team(s, team, prefix='备战', panel_key=READY, row_marker=badge,
                                         team_label=label, compound=compound)
    deployed_marker = '备战预设已出战'
    already_deployed = bool(preset_row_marker(s.tick, deployed_marker, label))
    portraits = ()
    if not already_deployed:
        yield from press(s, 'preset', '备战预设出战', timeout)
        if not (yield from wait_for(s, lambda tick: not tick.match(slider))):
            raise TimeoutError('秘闻出战后备战预设面板未关闭')

        yield from press(s, 'preset', '备战预设灯笼', timeout)
        yield from s.wait(slider, timeout=timeout)
        yield from select_preset_group(s, group, prefix='备战', panel_key=READY, group_order=preset.group_order)
        label = yield from ready_team_label(s, team, badge, compound=compound)
        selected = preset_row_marker(s.tick, '备战选中队伍边框', label)
        marked = s.tick.match(locator('preset', deployed_marker))
        if not selected or (marked and not preset_row_marker(s.tick, deployed_marker, label)):
            raise RuntimeError(f'未确认秘闻备战的「{team}」已出战')
        if not marked:
            # The game may omit the crossed swords when deployment leaves the same lineup in place.
            x, y = selected[:2]
            image = s.tick.image
            portraits = tuple(gray_portrait(image, x + dx, y + 77, 60) for dx in (134, 210, 286, 363, 440))
    # The margin outside the picker closes it without reapplying the formation.
    yield from preset_area(s, (853, 647, 22, 22))
    if not (yield from wait_for(s, lambda tick: not tick.match(slider))):
        raise TimeoutError('确认秘闻出战后备战预设面板未关闭')
    if portraits:
        match_team = prepared_team_matcher(portraits)
        yield from press(s, 'preset', '备战调整御魂', timeout)
        yield from s.wait(locator('preset', '备战御魂页'), timeout=timeout)
        matches = yield from wait_for(s, lambda tick: match_team(tick.image), 4000)
        yield from press(s, 'preset', '备战御魂返回', timeout)
        yield from s.wait(locator('preset', '备战预设灯笼'), timeout=timeout)
        if not matches:
            raise RuntimeError(f'秘闻实际出战式神与「{team}」不一致')
    source = '实际出战式神' if portraits else '出战标记'
    explain(s.tick, f'已确认秘闻预设出战 · {preset.reference}', evidence=source, already_deployed=already_deployed,
            preset_group=group, preset_team=team)
