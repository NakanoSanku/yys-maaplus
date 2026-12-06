"""秘闻副本剧情、战斗标记与奖励分享。"""
from dataclasses import dataclass, replace
from functools import lru_cache

from maaplus import CONTINUE, YIELD
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

from ..dungeon_choices import SECRET_AUTO_DUNGEON, SECRET_CURRENT_RACE, SECRET_DUNGEONS, SECRET_FLOOR_PREFIXES
from ..logic import explain
from ..navigation import Scene
from ..routes import secret_story
from ..steps import boxes, Marking, now, ocr_rows, Outcome, require_transition, stable_row, step, switch_buffs, wait_for
from ..settings import preset_name
from ..presets import apply_preset_souls, catalog_compound_team, find_preset_label, preset_area, preset_label, preset_row_marker, select_preset_group, select_preset_team
from ..ui import any_hit, click, locator
from ..ui.screens.secret.secret_challenge import SecretChallengeUI
from ..ui.screens.secret.secret_selection import SecretSelectionUI
from .common import navigate, press
from .dungeon import challenge, challenge_button, DungeonHandler, DungeonRun, Hook, lock, Phase


ROSTER = '式神录队伍预设'
READY = '备战预设滑块'
DUNGEON_ORDER = {name: index for index, name in enumerate(SECRET_DUNGEONS)}
FLOOR_NUMBERS = {name: number for number, name in enumerate(SECRET_FLOOR_PREFIXES, 1)}
# Positions of the first and last card corners in the two clamped 1280×720 views.
RACE_ROW_PITCH = 135
RACE_FIRST_REWARD = 7
RACE_EDGE_ROW_Y = {1: 148, 10: 506}
RACE_SCROLL = [(366, 557), (366, 275)]


def dungeon_name(text):
    return '溯间鲤踪' if text == '溯问鲤踪' else text


def normal_title(tick):
    rows = ocr_rows(tick.match(SecretChallengeUI.普通副本标题))
    return dungeon_name(rows[0][0]) if len(rows) == 1 else None


def labeled_rows(tick, marker, key, visible):
    rows = {}
    for text, box in ocr_rows(tick.match(marker)):
        if (label := key(text)) is not None and visible(box):
            rows[label] = None if label in rows else box
    return {label: box for label, box in rows.items() if box is not None}


def dungeon_rows(tick):
    rows = labeled_rows(tick, SecretSelectionUI.副本名称, dungeon_name,
                        lambda box: box[1] >= 150 and box[1] + box[3] <= 620)
    return {name: box for name, box in rows.items() if name in DUNGEON_ORDER}


def floor_rows(tick):
    return labeled_rows(tick, SecretChallengeUI.层标题, lambda text: FLOOR_NUMBERS.get(text[:1]),
                        lambda box: box[1] >= 124 and box[3] >= 24)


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


def seek_row(s, read, target, points, forward, timeout, *, accept=None):
    deadline = now(s.tick) + timeout
    rows = read(s.tick)
    for direction in (forward, not forward):
        for _ in range(10):
            if target in rows and (accept is None or accept(rows[target])):
                return rows[target]
            if now(s.tick) >= deadline or not rows:
                return None
            new_rows = yield from scroll_rows(s, read, points if direction else points[::-1])
            if not new_rows:
                return None
            if same_rows(rows, new_rows):
                break
            rows = new_rows
    row = rows.get(target)
    return row if row and (accept is None or accept(row)) else None


def selected_card(tick, name):
    row = dungeon_rows(tick).get(name)
    if row is None:
        return False
    return any((x >= 550) == (row[0] >= 550) and 0 <= row[1] - y <= 30
               for x, y, _, _ in boxes(tick.match(SecretSelectionUI.选中副本右上角)))


def enter_dungeon(s, name, timeout):
    if not (yield from wait_for(s, dungeon_rows, min(timeout, 3500))):
        raise TimeoutError('未确认普通秘闻副本列表已显示')
    rows = dungeon_rows(s.tick)
    forward = DUNGEON_ORDER[name] > min(DUNGEON_ORDER[visible] for visible in rows)
    row = yield from seek_row(s, dungeon_rows, name, [(420, 550), (420, 297)], forward, timeout)
    if row is None:
        raise TimeoutError(f'秘闻列表未找到「{name}」')
    for _ in range(2):
        if selected_card(s.tick, name):
            break
        row = dungeon_rows(s.tick).get(name)
        if row is None or not s.tick.click_area(row):
            raise RuntimeError(f'未能选中秘闻「{name}」')
        yield CONTINUE
        if (yield from wait_for(s, lambda tick: selected_card(tick, name), 3000)):
            break
    if not selected_card(s.tick, name) or not click(s.tick, 'secret_selection', '进入秘闻'):
        raise RuntimeError(f'未确认已选中「{name}」并可进入')
    yield CONTINUE
    if not (yield from wait_for(s, lambda tick: normal_title(tick) == name, timeout)):
        raise TimeoutError(f'进入秘闻后未确认普通副本「{name}」')


def in_secret_race(tick):
    return bool(tick.match(SecretChallengeUI.竞速页标记))


def enter_race(s, timeout):
    marker = SecretSelectionUI.竞速卡片

    def select_first(session):
        if not click(session.tick, 'secret_selection', '选择秘闻'):
            return False
        yield CONTINUE
        return (yield from wait_for(session, lambda tick: tick.match(marker), 2400))

    if not s.tick.match(marker) and not (yield from select_first(s)):
        deadline = now(s.tick) + timeout
        rows = dungeon_rows(s.tick)
        while rows and now(s.tick) < deadline:
            new_rows = yield from scroll_rows(s, dungeon_rows, [(420, 229), (420, 590)])
            if not new_rows or same_rows(rows, new_rows):
                break
            rows = new_rows
        if not (yield from select_first(s)):
            raise RuntimeError('秘闻目录未确认本期竞速卡片')
    if not click(s.tick, 'secret_selection', '进入秘闻'):
        raise RuntimeError('本期竞速卡片已选中，进入按钮未显示')
    yield CONTINUE
    if not (yield from wait_for(s, in_secret_race, timeout)):
        raise TimeoutError('点击进入后未确认本期竞速挑战页')


@lru_cache(maxsize=512)
def race_reward_at(row_y):
    return replace(SecretChallengeUI.竞速首奖数量, roi=(325, row_y + 87, 22, 18))


def race_rows(tick):
    if not in_secret_race(tick):
        return {}
    anchors = []
    for y in sorted({y for _, y, _, _ in boxes(tick.match(SecretChallengeUI.竞速层边角))}):
        if not anchors or y - anchors[-1] > 2:
            anchors.append(y)
    offsets = []
    for y in anchors:
        if y + 105 > 628:
            continue  # The corner is visible while the number is still below the clipping line.
        text = tick.match(race_reward_at(y)).text
        if text:
            floor, remainder = divmod(int(text), RACE_FIRST_REWARD)
            if not remainder and 1 <= floor <= 10:
                offsets.append(y - (floor - 1) * RACE_ROW_PITCH)
    # Two independently read rewards must imply the same top of the list.
    if len(offsets) < 2 or max(offsets) - min(offsets) > 3:
        return {}
    origin = min(offsets)
    rows = {}
    for y in anchors:
        index = round((y - origin) / RACE_ROW_PITCH)
        if 0 <= index < 10 and abs(y - (origin + index * RACE_ROW_PITCH)) <= 3:
            rows[index + 1] = (215, y, 63, 33)
    return rows


def calibrate_race(s, timeout):
    if not (yield from wait_for(s, race_rows, min(timeout, 4000))):
        raise RuntimeError('竞速关卡至少需要两张位置与首奖数量一致的卡片')
    rows = race_rows(s.tick)

    def at_edge(floor, box):
        return abs(box[1] - RACE_EDGE_ROW_Y[floor]) <= 4

    if any(floor in rows and at_edge(floor, rows[floor]) for floor in RACE_EDGE_ROW_Y):
        return
    edge = 1 if min(rows) <= 5 else 10
    if not (yield from seek_row(s, race_rows, edge, RACE_SCROLL, edge == 10, timeout,
                                accept=lambda box: at_edge(edge, box))):
        raise RuntimeError('竞速列表首末位置与关卡数量未能核对')


def selected_race_floor(tick):
    fills = boxes(tick.match(SecretChallengeUI.竞速选中层底色))
    rows = race_rows(tick) if fills else {}
    selected = [floor for floor, row in rows.items() if any(abs(top + 5 - row[1]) <= 8 for _, top, _, _ in fills)]
    return selected[0] if len(selected) == 1 else None


def selected_floor(tick):
    fills = boxes(tick.match(SecretChallengeUI.选中层底色))
    if not fills:
        return None
    # Sample the plain strip between the floor title and the reward icons.
    current = [floor for floor, row in floor_rows(tick).items()
               if any(13 <= top - row[1] <= 55 for _, top, _, _ in fills)]
    return current[0] if len(current) == 1 else None


def select_floor(s, target, timeout, *, race=False):
    read, selected, locked = (race_rows, selected_race_floor, SecretChallengeUI.竞速层未解锁) if race else (
        floor_rows, selected_floor, SecretChallengeUI.层未解锁)
    if not (yield from wait_for(s, read, min(timeout, 3500))):
        raise TimeoutError('未识别到可核对的秘闻层列表')
    points = RACE_SCROLL if race else [(365, 548), (365, 307)]
    row = yield from seek_row(s, read, target, points, target > max(read(s.tick)), timeout)
    if row is None:
        raise TimeoutError(f'秘闻列表未找到第 {target} 层')
    if selected(s.tick) == target:
        return
    locks = boxes(s.tick.match(locked))
    if any(15 < lock[1] - row[1] < 100 for lock in locks):
        raise RuntimeError(f'秘闻第 {target} 层尚未解锁')
    if not s.tick.click_area(row):
        raise RuntimeError(f'点击秘闻第 {target} 层失败')
    yield CONTINUE
    if not (yield from wait_for(s, lambda tick: selected(tick) == target, min(timeout, 3500))):
        raise TimeoutError(f'点击后未确认已选中秘闻第 {target} 层')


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
        assigned = set()
        for y in (315, 396, 479, 560, 643):
            windows = sliding_window_view(gray_portrait(actual, 1191, y, 42), (24, 24))
            normalized = normalize_portraits(windows)
            scores = (normalized.reshape(-1, references.shape[1]) @ references.T).max(axis=0)
            # Keep the original accumulation near the cutoff.
            for index in np.flatnonzero(np.abs(scores - 0.80) <= 1e-4):
                scores[index] = (normalized * cores[index]).sum(axis=(-2, -1)).max()
            candidates = np.flatnonzero((scores.reshape(len(preview), len(sizes)) >= 0.80).any(axis=1))
            # Each slot must match one distinct portrait, regardless of order.
            if candidates.size != 1 or candidates[0] in assigned:
                return False
            assigned.add(candidates[0])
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
        gestures = (probe, top, top, probe, top)
        if not roster_group_at(rows, 1):
            gestures = (top, *gestures)
        for points in gestures:
            current = yield from scroll_rows(s, read, points)
            moved = list_displacement(rows, current)
            rows = current
            # A long drag stopped well short of its travel after moving the same rows down.
            # An unchanged screenshot by itself could also mean the gesture was ignored.
            if points == top and moved is not None and 7 <= moved < 390 and roster_group_at(rows, 1):
                break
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
    teams = [preset_name(text) for text, box in labels if abs(box[1] - soul[1]) <= 19]
    if len(teams) != 1 or not teams[0]:
        raise RuntimeError(f'式神录未识别到第 {number} 队及同排御魂按钮')
    return teams[0], soul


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


def equip_roster_preset(s, value):
    yield from press(s, 'secret_challenge', '秘闻式神录')
    yield from press(s, 'preset', '式神录预设')
    yield from s.wait(locator('preset', ROSTER))
    preset = yield from equip_roster_team(s, value)
    explain(s.tick, f'已确认秘闻预设御魂 · {value}', preset_group=preset.group, preset_team=preset.team)
    yield from press(s, 'preset', '式神录返回')
    yield from s.wait(locator('secret_challenge', '秘闻式神录'))
    return preset


def ready_team_label(s, team, badge, *, compound=None):
    label = yield from find_preset_label(s, '备战预设队名', team, scrolls=10, panel_key=READY,
                                         row_marker=badge, compound=compound)
    # Leave room for the crossed swords and the portrait row below the name.
    if not badge or label[1] <= 530:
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


def deploy_ready_preset(s, preset):
    group, team, badge = preset.group, preset.team, preset.ready_badge
    compound = catalog_compound_team(group, team) if '/' in preset.reference else None
    slider = locator('preset', READY)
    yield from press(s, 'preset', '备战预设灯笼')
    yield from s.wait(slider)
    yield from select_preset_group(s, group, prefix='备战', panel_key=READY, group_order=preset.group_order)
    label = yield from ready_team_label(s, team, badge, compound=compound)
    label = yield from select_preset_team(s, team, prefix='备战', panel_key=READY, row_marker=badge,
                                         team_label=label, compound=compound)
    deployed_marker = '备战预设已出战'
    already_deployed = bool(preset_row_marker(s.tick, deployed_marker, label))
    portraits = ()
    if not already_deployed:
        yield from press(s, 'preset', '备战预设出战')
        if not (yield from wait_for(s, lambda tick: not tick.match(slider))):
            raise TimeoutError('秘闻出战后备战预设面板未关闭')

        yield from press(s, 'preset', '备战预设灯笼')
        yield from s.wait(slider)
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
        yield from press(s, 'preset', '备战调整御魂')
        yield from s.wait(locator('preset', '备战御魂页'))
        matches = yield from wait_for(s, lambda tick: match_team(tick.image), 4000)
        yield from press(s, 'preset', '备战御魂返回')
        yield from s.wait(locator('preset', '备战预设灯笼'))
        if not matches:
            raise RuntimeError(f'秘闻实际出战式神与「{team}」不一致')
    source = '实际出战式神' if portraits else '出战标记'
    explain(s.tick, f'已确认秘闻预设出战 · {preset.reference}', evidence=source, already_deployed=already_deployed,
            preset_group=group, preset_team=team)


@dataclass
class SecretRun(DungeonRun):
    roster_preset: RosterPreset | None = None
    deployed: bool = False
    dungeon_title: str | None = None


class SecretHook:
    def __init__(self, marking, run):
        self.marking = marking
        self.formation = run
        self.stop_reason = ''
        self.story_retry_at = None
        self.story_absent = False

    def run(self, s, phase):
        if step(s.tick, success=(), failure=(), intermediate=('秘闻对话',)) is not Outcome.NONE:
            self.story_absent = False
            yield CONTINUE
            return Hook.HANDLED
        if s.tick.match(locator('secret_story', '秘闻剧情界面')):
            self.story_absent = False
            if (self.story_retry_at is None or now(s.tick) >= self.story_retry_at) and secret_story(s.tick):
                self.story_retry_at = now(s.tick) + 2000
            yield CONTINUE
            return Hook.HANDLED
        if self.story_retry_at is not None:
            if not self.story_absent:
                self.story_absent = True
                yield CONTINUE
                return Hook.HANDLED
            self.story_retry_at = None
            self.story_absent = False
        run = self.formation
        if phase is not Phase.RESULT and run.roster_preset is not None and not run.deployed:
            if s.tick.match(locator('preset', '备战预设灯笼')):
                yield from deploy_ready_preset(s, run.roster_preset)
                run.deployed = True
                run.applied_preset = f'{run.roster_preset.group}/{run.roster_preset.team}'
                battle = run.active_battle
                if battle is not None and battle.attempts:
                    battle.selection['team_preset'] = run.applied_preset
                return Hook.HANDLED
            if any_hit(s.tick, '准备', ('准备', '准备一')):
                yield CONTINUE  # Do not start combat until the intended formation is visible.
                return Hook.HANDLED
        if phase is Phase.BATTLE and self.marking.step(s.tick):
            yield CONTINUE
            return Hook.HANDLED
        return Hook.NONE


class SecretHandler(DungeonHandler):
    run_type = SecretRun
    allow_missing_lock = True
    share_key = '分享'
    preparation_markers = (locator('preset', '备战预设灯笼'),)

    def start(self, s, run):
        config = self.settings
        dungeon = run.dungeon_title or config.dungeon
        if dungeon == SECRET_CURRENT_RACE:
            if not in_secret_race(s.tick):
                yield from navigate(s, self.navigator, Scene.SECRET_SELECT, config.wait_timeout_ms)
                yield from enter_race(s, config.wait_timeout_ms)
        elif dungeon != SECRET_AUTO_DUNGEON:
            if normal_title(s.tick) != dungeon or not self.challenge_page(s.tick):
                yield from navigate(s, self.navigator, Scene.SECRET_SELECT, config.wait_timeout_ms)
                yield from enter_dungeon(s, dungeon, config.wait_timeout_ms)
        elif config.floor and not self.challenge_page(s.tick):
            yield from navigate(s, self.navigator, Scene.SECRET, config.wait_timeout_ms)
        if dungeon != SECRET_AUTO_DUNGEON or config.floor:
            if not (yield from wait_for(s, lambda tick: self.challenge_page(tick)
                                        and (in_secret_race(tick) or normal_title(tick)), 4000)):
                raise RuntimeError('未确认秘闻挑战页的副本名称或竞速标记')
            race = in_secret_race(s.tick)
            run.dungeon_title = SECRET_CURRENT_RACE if race else normal_title(s.tick)
            if dungeon != SECRET_AUTO_DUNGEON:
                self.verify_dungeon(s.tick, dungeon)
            if config.floor:
                if race:
                    yield from calibrate_race(s, config.wait_timeout_ms)
                yield from select_floor(s, config.floor, config.wait_timeout_ms, race=race)
            suffix = f'第 {config.floor} 层' if config.floor else '跟随游戏层数'
            explain(s.tick, f'已确认秘闻「{run.dungeon_title}」 · {suffix}',
                    secret_dungeon=run.dungeon_title, secret_floor=config.floor)
        if not (config.preset_enabled and s.tick.match(locator('secret_challenge', '秘闻式神录'))):
            return (yield from super().start(s, run))
        run.roster_preset = yield from equip_roster_preset(s, config.preset)
        if s.tick.match(locator('secret_challenge', '秘闻上锁')):
            yield from require_transition(s, 'secret_challenge', '秘闻上锁',
                                          lambda tick: tick.match(locator('secret_challenge', '秘闻解锁')),
                                          timeout=config.wait_timeout_ms)
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        return self.battle

    def challenge_page(self, tick):
        return challenge_button(tick, 'secret_challenge', ('体力挑战',)) or super().challenge_page(tick)

    @staticmethod
    def verify_dungeon(tick, expected):
        actual = SECRET_CURRENT_RACE if in_secret_race(tick) else normal_title(tick)
        if actual != expected:
            raise RuntimeError(f'本次秘闻要求「{expected}」，当前识别为「{actual or "未知"}」')
        return actual

    def observe_challenge(self, tick):
        run = self.last_run
        if run.roster_preset is not None and not run.deployed and any_hit(tick, self.spec.group, self.spec.locked):
            raise RuntimeError('秘闻预设尚未出战，当前阵容已锁定')
        if run.dungeon_title is not None:
            title = self.verify_dungeon(tick, run.dungeon_title)
        else:
            title = SECRET_CURRENT_RACE if in_secret_race(tick) else normal_title(tick)
        selection = super().observe_challenge(tick)
        if title is not None:
            floor = selected_race_floor(tick) if title == SECRET_CURRENT_RACE else selected_floor(tick)
            wanted = self.settings.floor
            if wanted and floor != wanted:
                raise RuntimeError(f'秘闻开打前未确认第 {wanted} 层')
            if title == SECRET_CURRENT_RACE or title in DUNGEON_ORDER:
                selection['dungeon'] = title
            if floor is not None:
                selection['floor'] = floor
        return selection

    def engage(self, s):
        if s.tick.match(locator('secret_challenge', '体力挑战')):
            return challenge(s, 'secret_challenge', ('体力挑战',), submit=self.submit_challenge)
        return super().engage(s)

    def battle(self, s, run):
        config, spec = self.settings, self.spec
        if run.dungeon_title is not None and run.completed < config.times:
            self.verify_dungeon(s.tick, run.dungeon_title)
            if config.floor:
                yield from select_floor(s, config.floor, config.wait_timeout_ms, race=run.dungeon_title == SECRET_CURRENT_RACE)
            run.next_challenge = None  # The last settlement can advance the selected floor.
        if run.deployed:
            if config.lock_team:
                yield from lock(s, spec.group, spec.unlocked, spec.locked, config.wait_timeout_ms,
                                allow_missing=self.allow_missing_lock)
            # An unlocked layout must verify the roster again at the next preparation screen.
            run.deployed = bool(any_hit(s.tick, spec.group, spec.locked))
            if not run.deployed:
                run.applied_preset = None
        next_phase = yield from super().battle(s, run)
        if (next_phase == self.battle and run.completed < config.times and spec.preemptible
                and config.floor and run.dungeon_title is not None):
            suspended = s.tick.context.excluded_seconds
            yield YIELD
            if s.tick.context.excluded_seconds != suspended:
                run.next_challenge = None
                run.deployed = False
                run.applied_preset = None
                run.roster_preset = None
                return self.start
        return next_phase

    def make_hook(self):
        return SecretHook(Marking(self.settings.mark, self.settings.mark_position), self.last_run)
