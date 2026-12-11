"""只读扫描式神录中的队伍预设，使用已确认的分组和队伍标题。"""
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import lru_cache

from maaplus import CONTINUE
import numpy as np

from ..navigation import Scene
from ..persistence import Journal, ROSTER_CATALOG_JOURNAL
from ..settings import preset_name, valid_preset_reference
from ..steps import boxes, ocr_rows, wait_for
from ..presets import preset_row_marker
from ..ui.screens.battle.preset import RosterPresetUI as Roster
from .common import CountedHandler, Status, navigate
from .roster_presets import gray_portrait, normalize_portraits, numbered_roster_group, short_roster_group_list


GROUP_SCROLL = [(1170, 571), (1170, 211)]
TEAM_SCROLL = [(850, 565), (850, 360)]
TEAM_SCROLL_FALLBACK = [(850, 555), (850, 408)]
TEAM_REWIND = [(850, 171), (850, 588)]


class UnconfirmedTeamRange(RuntimeError):
    pass


class RosterGroupNotFound(RuntimeError):
    pass


class AmbiguousRosterGroups(RuntimeError):
    def __init__(self, names):
        self.names = tuple(names)
        super().__init__('式神录里有无法区分的预设分组名称：' + '、'.join(self.names))


def check_group_names(rows):
    duplicates = [name for name, count in Counter(keys(rows)).items() if count > 1]
    if duplicates:
        raise AmbiguousRosterGroups(duplicates)


@dataclass(frozen=True)
class Row:
    name: str
    box: tuple[int, int, int, int]
    ink: np.ndarray | None = field(default=None, repr=False, compare=False)
    integrity: dict | None = field(default=None, repr=False, compare=False)

    @property
    def key(self):
        return preset_name(self.name)


@dataclass(frozen=True)
class TeamPage:
    rows: tuple[Row, ...]
    at_top: bool
    at_end: bool


def team_integrity(image, top, empty_boxes, warnings):
    if not isinstance(image, np.ndarray) or image.shape != (720, 1280, 3) or top + 129 > 623:
        return None  # The next scroll can supply an unclipped card.
    centers = (649, 731, 812, 894, 975)
    empty = [slot for slot, x in enumerate(centers, 1) if any(
        abs(left + w / 2 - x) <= 8 and abs(y + h / 2 - (top + 90)) <= 8 for left, y, w, h in empty_boxes)]
    faces = {}
    duplicates = []
    for slot, x in enumerate(centers, 1):
        if slot in empty:
            continue
        face = gray_portrait(image, x, top + 92, 40)
        if face.std() < 15:
            continue
        face = normalize_portraits(face)
        duplicates.extend([other, slot] for other, previous in faces.items() if float((face * previous).sum()) >= .995)
        faces[slot] = face
    soul = any(top <= y + h / 2 <= top + 129 for _, y, _, h in warnings)
    return {'empty_slots': empty, 'duplicate_slots': duplicates, 'missing_souls': soul}


def in_panel(tick):
    return bool(tick.match(Roster.式神录标题) and tick.match(Roster.式神录队伍预设))


def group_rows(tick, marker=Roster.式神录预设组名):
    if not in_panel(tick):
        return ()
    rows = (Row(text.strip(), box) for text, box in ocr_rows(tick.match(marker))
            if box[1] >= 84 and box[3] >= 27 and box[1] + box[3] <= 623)
    return tuple(sorted((row for row in rows if row.key and '/' not in row.name), key=lambda row: row.box[1]))


def team_page(tick, *, require_top=False):
    if not in_panel(tick):
        return None
    top_marker = Roster.式神录预设列表顶部
    if require_top and not tick.match(top_marker):
        return None
    headers = []
    for top in sorted(box[1] for box in boxes(tick.match(Roster.式神录队伍行))):
        if not headers or top - headers[-1] > 4:
            headers.append(top)
    if any(not 147 <= lower - upper <= 154 for upper, lower in zip(headers, headers[1:])):
        return None
    aligned = not headers or abs(headers[0] - 136) <= 4
    if require_top and not aligned:
        return None
    visible = [top for top in headers if top + 47 <= 623]
    labels = ocr_rows(tick.match(Roster.式神录队伍行文字)) if visible else ()
    real_cards = visible and isinstance(tick.image, np.ndarray)
    empty_boxes = boxes(tick.match(Roster.式神录空式神槽)) if real_cards else ()
    warnings = boxes(tick.match(Roster.式神录缺魂文字)) if real_cards else ()
    rows = []
    for top in visible:
        pieces = sorted(((text, box) for text, box in labels
                         if top + 6 <= box[1] + box[3] / 2 <= top + 43), key=lambda label: label[1][0])
        name = ' '.join(text.strip() for text, _ in pieces)
        image = tick.image
        ink = image[top + 9:top + 48, 576:876, 1] < 120 if isinstance(image, np.ndarray) else None
        rows.append(Row(name, (519, top, 32, 11), ink, team_integrity(image, top, empty_boxes, warnings)))
    at_top = aligned and (require_top or bool(tick.match(top_marker)))
    at_end = (at_top and len(headers) <= 3) or bool(tick.match(Roster.式神录预设列表底部))
    return TeamPage(tuple(rows), at_top, at_end)


def same_rows(first, second):
    return len(first) == len(second) and all(
        left.key == right.key and abs(left.box[1] - right.box[1]) <= 3
        for left, right in zip(first, second)
    )


def stable_view(s, read, timeout=5200):
    samples = []
    previous_bounds = None
    confirmed = None

    def settled(tick):
        nonlocal previous_bounds, confirmed
        current = read(tick)
        if current is None:
            samples.clear()
            return False
        page = isinstance(current, TeamPage)
        rows = current.rows if page else current
        bounds = (current.at_top, current.at_end) if page else None
        if samples and (bounds != previous_bounds or len(samples[0]) != len(rows) or any(
            abs(old.box[1] - new.box[1]) > 3 for old, new in zip(samples[0], rows)
        )):
            samples.clear()
        previous_bounds = bounds
        samples.append(rows)
        if len(samples) > 5:
            samples.pop(0)
        if len(samples) < 2:
            return False
        agreed = []
        for row, observed in zip(rows, zip(*samples)):
            choices = Counter(item.key for item in observed if item.key)
            if not choices:
                return False
            key, votes = choices.most_common(1)[0]
            if votes * 2 <= len(samples):
                return False
            latest = next(item for item in reversed(observed) if item.key == key)
            readings = [item.integrity for item in observed if item.key == key and item.integrity is not None]
            signal = readings[-1] if len(readings) >= 2 and readings[-1] == readings[-2] else None
            agreed.append(replace(row, name=latest.name, integrity=signal))
        confirmed = replace(current, rows=tuple(agreed)) if page else tuple(agreed)
        return True

    if (yield from wait_for(s, settled, timeout)):
        return confirmed


def keys(rows):
    return tuple(row.key for row in rows)


def append_rows(seen, current):
    saved, visible = keys(seen), keys(current)
    for overlap in range(min(len(seen), len(current)), 0, -1):
        if saved[-overlap:] == visible[:overlap]:
            return seen + current[overlap:]
    raise RuntimeError('预设列表滑动前后没有重叠行，无法确认读取范围')


def same_card(before, after):
    if before.key == after.key:
        return True
    if before.ink is None or after.ink is None:
        return False
    # Compare the dark title pixels, allowing for minor rounding as the card scrolls.
    title = before.ink[2:-2]
    count = np.count_nonzero(title)
    for offset in range(5):
        shifted = after.ink[offset:offset + len(title)]
        total = count + np.count_nonzero(shifted)
        if total and 2 * np.count_nonzero(title & shifted) >= 0.83 * total:
            return True
    return False


def merge_team_rows(seen, before, after, travel=-150):
    overlaps = []
    for count in range(1, min(len(before), len(after)) + 1):
        pairs = tuple(zip(before[-count:], after[:count]))
        offsets = [right.box[1] - left.box[1] for left, right in pairs]
        if -300 <= min(offsets) <= max(offsets) <= 3 and max(offsets) - min(offsets) <= 4:
            if all(same_card(left, right) for left, right in pairs):
                overlaps.append((abs(sum(offsets) / count - travel), -count))
    if not overlaps:
        raise UnconfirmedTeamRange('预设队伍列表滑动后无法确认唯一的重叠范围')
    _, negative_count = min(overlaps)
    overlap = -negative_count
    # Prefer the complete title when the same card gains a suffix on a later read.
    names = tuple(right if right.key != left.key and right.key.startswith(left.key)
                  or (left.integrity is None and right.key == left.key and right.integrity is not None) else left
                  for left, right in zip(seen[-overlap:], after[:overlap]))
    return seen[:-overlap] + names + after[overlap:]


def scroll(s, points):
    if not s.tick.swipe(points, duration=520):
        raise RuntimeError('预设列表滑动失败')
    yield CONTINUE


def fixed_groups(s):
    page = yield from stable_view(s, lambda tick: group_rows(tick) or None)
    if page is None:
        raise TimeoutError('未确认预设分组的列表读数')
    return page


def top_team_page(s):
    # The group highlight and the scrollable cards can settle on different frames.
    for attempt in range(6):
        if attempt or not s.tick.match(Roster.式神录预设列表顶部):
            knobs = boxes(s.tick.match(Roster.式神录预设列表滑块)) if attempt == 0 else ()
            points = TEAM_REWIND
            if len(knobs) == 1:
                x, y, width, height = knobs[0]
                center = (x + width // 2, y + height // 2)
                if center[1] >= 156:
                    points = [center, (1043, 145)]
            yield from scroll(s, points)
        page = yield from stable_view(s, lambda tick: team_page(tick, require_top=True), timeout=1800)
        if page is not None:
            return page
    raise TimeoutError('未确认队伍列表顶部')


class ScannedTeams(list):
    """Keep unambiguous picker names and the original indexed records for an audit."""
    def __init__(self, rows):
        counts = Counter(keys(rows))
        super().__init__(row.name for row in rows if counts[row.key] == 1)
        self.entries = [{'name': row.name, 'position': index, 'integrity': row.integrity}
                        for index, row in enumerate(rows, 1)]


def read_team_rows(s, page, step):
    recorded = page.rows
    for _ in range(18):
        if page.at_end:
            break
        yield from scroll(s, step)
        next_page = yield from stable_view(s, team_page)
        if next_page is None:
            raise UnconfirmedTeamRange('未确认预设队伍的列表读数')
        recorded = merge_team_rows(recorded, page.rows, next_page.rows, step[-1][1] - step[0][1])
        page = next_page
    if not page.at_end:
        raise TimeoutError('未确认队伍列表底部')
    return ScannedTeams(recorded)


def read_group_teams(s):
    page = yield from top_team_page(s)
    try:
        return (yield from read_team_rows(s, page, TEAM_SCROLL))
    except UnconfirmedTeamRange:
        # Restart from the confirmed start after a drag that may have skipped an overlap.
        page = yield from top_team_page(s)
        return (yield from read_team_rows(s, page, TEAM_SCROLL_FALLBACK))


@lru_cache(maxsize=64)
def selected_group_label(border_top):
    label = Roster.式神录预设组名
    x, y, width, height = label.roi
    top = max(y, border_top - 19)
    bottom = min(y + height, border_top + 65)
    return replace(label, roi=(x, top, width, bottom - top))


def selected_group(tick, target):
    if not in_panel(tick) or not tick.match(Roster.式神录选中小组边框):
        return None

    border = preset_row_marker(tick, '式神录选中小组边框', target.box)
    if border:
        rows = [row for row in group_rows(tick, selected_group_label(border[1])) if abs(row.box[1] - border[1]) <= 19]
        if len(rows) == 1 and rows[0].key == target.key:
            return rows[0]

    # A click can move the list, and some labels only read correctly in the full sidebar.
    visible = [row for row in group_rows(tick) if row.key == target.key]
    if len(visible) != 1:
        return None
    row = visible[0]
    return row if preset_row_marker(tick, '式神录选中小组边框', row.box) else None


def show_group(s, item):
    target = None

    def locate(tick):
        nonlocal target
        matches = [row for row in group_rows(tick) if row.key == item.key]
        target = matches[0] if len(matches) == 1 else None
        return target

    if not (yield from wait_for(s, locate, 1600)):
        raise RuntimeError(f'未定位到分组「{item.name}」')
    if preset_row_marker(s.tick, '式神录选中小组边框', target.box):
        return
    if not s.tick.click_area(target.box):
        raise RuntimeError(f'未定位到分组「{item.name}」')
    yield CONTINUE
    if not (yield from wait_for(s, lambda tick: selected_group(tick, target), 4200)):
        raise TimeoutError(f'未确认分组「{item.name}」已显示')


def scan_preset_rows(s, target=''):
    target_key = preset_name(target)
    yield from numbered_roster_group(s, 1)
    page = yield from fixed_groups(s)
    order = page
    teams_by_group = {}
    unchanged = 0
    for _ in range(32):
        check_group_names(page)
        for group in page:
            if group.key in teams_by_group or (target_key and target_key != group.key):
                continue
            yield from show_group(s, group)
            try:
                teams = yield from read_group_teams(s)
            except (RuntimeError, TimeoutError) as exc:
                raise RuntimeError(f'分组「{group.name}」{exc}') from exc
            result = {'name': group.name, 'teams': [name for name in teams if valid_preset_reference(f'{group.name}/{name}')]}
            if isinstance(teams, ScannedTeams):
                result['entries'] = teams.entries
            teams_by_group[group.key] = result
        # Selecting the bottom group can scroll the rail on its own.
        after = yield from fixed_groups(s)
        if same_rows(page, after):
            yield from scroll(s, GROUP_SCROLL)
            after = yield from fixed_groups(s)
            unchanged = unchanged + 1 if same_rows(page, after) else 0
        else:
            unchanged = 0
        if unchanged and (unchanged >= 2 or after[-1].key == '默认' or short_roster_group_list(s.tick)):
            if target_key and target_key not in teams_by_group:
                raise RosterGroupNotFound(f'未在式神录的预设分组中找到「{target}」')
            return [dict(teams_by_group[group.key], **({'position': index} if 'entries' in teams_by_group[group.key] else {}))
                    for index, group in enumerate(order, 1) if group.key in teams_by_group]
        order = append_rows(order, after)
        check_group_names(order)
        page = after
    raise TimeoutError('未确认式神录预设分组列表底部')


def merge_catalog_group(catalog, group, updated):
    saved = catalog.get('groups', [])
    if not isinstance(saved, list) or any(
        not isinstance(item, dict) or not isinstance(item.get('name'), str) for item in saved
    ):
        raise ValueError('队伍预设记录的分组格式无效，请重新读取全部分组')
    key = preset_name(group['name'])
    matches = [index for index, item in enumerate(saved) if preset_name(item['name']) == key]
    if len(matches) > 1:
        raise ValueError('队伍预设记录中有重名分组，请重新读取全部分组')
    previous_read = catalog.get('updated_at', '')
    groups = [{'updated_at': previous_read, **item} for item in saved]
    current = {**group, 'updated_at': updated}
    if matches:
        groups[matches[0]] = current
    else:
        groups.append(current)
    return {**catalog, 'updated_at': updated, 'groups': groups}


class RosterCatalogHandler(CountedHandler):
    def __init__(self, settings, navigator, journal=None):
        super().__init__(settings, navigator)
        self.journal = journal or Journal(ROSTER_CATALOG_JOURNAL)

    def start(self, s, run):
        target = self.settings.group if self.settings.mode == 'group' else ''
        yield from navigate(s, self.navigator, Scene.ROSTER_PRESETS, self.settings.wait_timeout_ms)
        try:
            groups = yield from (scan_preset_rows(s, target) if target else scan_preset_rows(s))
        except (RuntimeError, TimeoutError) as exc:
            if isinstance(exc, AmbiguousRosterGroups):
                catalog = self.journal.read()
                conflicts = dict(catalog.get('ambiguous_groups', {}))
                observed_at = datetime.now().astimezone().isoformat(timespec='seconds')
                conflicts.update(dict.fromkeys(exc.names, observed_at))
                self.journal.write({**catalog, 'ambiguous_groups': conflicts})
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
            status = Status.SKIPPED if isinstance(exc, RosterGroupNotFound) else Status.FAILED
            return self.finish(status, reason=str(exc), completed=0)
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        updated = datetime.now().astimezone().isoformat(timespec='seconds')
        if target:
            group, = groups
            catalog = merge_catalog_group(self.journal.read(), group, updated)
            if conflicts := catalog.get('ambiguous_groups'):
                conflicts.pop(preset_name(group['name']), None)
            if 'entries' in group:
                catalog.setdefault('complete', False)
            self.journal.write(catalog)
            teams = len(group['teams'])
            return self.finish(reason=f'已读取「{group["name"]}」的 {teams} 支预设队伍', completed=1,
                               groups=1, teams=teams, group_name=group['name'])
        self.journal.write({'updated_at': updated, 'complete': True, 'groups': groups})
        teams = sum(len(group['teams']) for group in groups)
        return self.finish(reason=f'已读取 {len(groups)} 组、{teams} 支预设队伍', completed=1,
                           groups=len(groups), teams=teams)
