"""秘闻副本剧情、战斗标记与奖励分享。"""
from dataclasses import dataclass, replace
from functools import lru_cache

from maaplus import CONTINUE, YIELD

from ..dungeon_choices import SECRET_AUTO_DUNGEON, SECRET_CURRENT_BAIZHAN, SECRET_CURRENT_RACE, SECRET_DUNGEONS, SECRET_FLOOR_PREFIXES
from ..logic import explain
from ..navigation import Scene
from ..routes import secret_story
from ..steps import boxes, Marking, now, ocr_rows, Outcome, require_transition, step, switch_buffs, wait_for
from ..ui import any_hit, click, locator
from ..ui.screens.secret.secret_challenge import SecretChallengeUI
from ..ui.screens.secret.secret_selection import SecretSelectionUI
from .common import navigate, press
from .dungeon import challenge, challenge_button, DungeonHandler, DungeonRun, Hook, lock, Phase
from .roster_presets import (
    deploy_ready_preset, equip_roster_team, labeled_rows, ROSTER, RosterPreset, same_rows, scroll_rows,
)

DUNGEON_ORDER = {name: index for index, name in enumerate(SECRET_DUNGEONS)}
FLOOR_NUMBERS = {name: number for number, name in enumerate(SECRET_FLOOR_PREFIXES, 1)}
FLOOR_NUMBERS['番'] = 11
WEEKLY_DUNGEONS = (SECRET_CURRENT_RACE, SECRET_CURRENT_BAIZHAN)
# Positions of the first and last card corners in the two clamped 1280×720 views.
RACE_ROW_PITCH = 135
RACE_FIRST_REWARD = 7
RACE_EDGE_ROW_Y = {1: 148, 10: 506}
RACE_SCROLL = [(366, 557), (366, 275)]


def dungeon_name(text):
    return '溯问鲤踪' if text == '溯间鲤踪' else text


def normal_title(tick):
    rows = ocr_rows(tick.match(SecretChallengeUI.普通副本标题))
    return dungeon_name(rows[0][0]) if len(rows) == 1 else None


def dungeon_rows(tick):
    rows = labeled_rows(tick, SecretSelectionUI.副本名称, dungeon_name,
                        lambda box: box[1] >= 150 and box[1] + box[3] <= 620)
    return {name: box for name, box in rows.items() if name in DUNGEON_ORDER}


def floor_rows(tick):
    return labeled_rows(tick, SecretChallengeUI.层标题, lambda text: FLOOR_NUMBERS.get(text[:1]),
                        lambda box: box[1] >= 124 and box[3] >= 24)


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


def weekly_title(tick):
    if in_secret_race(tick):
        return SECRET_CURRENT_RACE
    if tick.match(SecretChallengeUI.百战页标记):
        return SECRET_CURRENT_BAIZHAN
    return None


def enter_race(s, timeout, dungeon=SECRET_CURRENT_RACE):
    marker = SecretSelectionUI.竞速卡片 if dungeon == SECRET_CURRENT_RACE else SecretSelectionUI.百战卡片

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
            raise RuntimeError(f'秘闻目录未确认{dungeon}卡片')
    if not click(s.tick, 'secret_selection', '进入秘闻'):
        raise RuntimeError(f'{dungeon}卡片已选中，进入按钮未显示')
    yield CONTINUE
    if not (yield from wait_for(s, lambda tick: weekly_title(tick) == dungeon, timeout)):
        raise TimeoutError(f'点击进入后未确认{dungeon}挑战页')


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


def equip_roster_preset(s, value, timeout=30_000):
    yield from press(s, 'secret_challenge', '秘闻式神录', timeout)
    yield from press(s, 'preset', '式神录预设', timeout)
    yield from s.wait(locator('preset', ROSTER), timeout=timeout)
    preset = yield from equip_roster_team(s, value)
    explain(s.tick, f'已确认秘闻预设御魂 · {value}', preset_group=preset.group, preset_team=preset.team)
    yield from press(s, 'preset', '式神录返回', timeout)
    yield from s.wait(locator('secret_challenge', '秘闻式神录'), timeout=timeout)
    return preset


@dataclass
class SecretRun(DungeonRun):
    roster_preset: RosterPreset | None = None
    deployed: bool = False
    dungeon_title: str | None = None
    requested_floor: int = 0
    boss_preset_ready: bool = False
    first_rewards: int = 0


class SecretHook:
    def __init__(self, marking, run, wait_timeout_ms=30_000):
        self.wait_timeout_ms = wait_timeout_ms
        self.marking = marking
        self.formation = run
        self.stop_reason = ''
        self.story_retry_at = None
        self.story_absent = False

    def run(self, s, phase):
        if (phase is Phase.RESULT and s.tick.match(SecretChallengeUI.首通奖励)
                and s.tick.match(SecretChallengeUI.领取首奖)):
            yield from require_transition(s, 'secret_challenge', '领取首奖',
                                          lambda tick: not tick.match(SecretChallengeUI.首通奖励), attempts=1)
            self.formation.first_rewards += 1
            return Hook.HANDLED
        if step(s.tick, success=(), failure=(), intermediate=('秘闻对话',)) is not Outcome.NONE:
            self.story_absent = False
            if self.formation.active_battle is not None and phase is Phase.STARTING:
                self.formation.active_battle.entered = True
            yield CONTINUE
            return Hook.HANDLED
        if s.tick.match(locator('secret_story', '秘闻剧情界面')):
            self.story_absent = False
            if self.formation.active_battle is not None and phase is Phase.STARTING:
                self.formation.active_battle.entered = True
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
                yield from deploy_ready_preset(s, run.roster_preset, self.wait_timeout_ms)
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

    def finish_run(self, run):
        result = super().finish_run(run)
        if not self.settings.floor and run.dungeon_title in WEEKLY_DUNGEONS:
            result.details['target'] = min(self.settings.times, 10 if self.settings.stop_after_floor_10 else 11)
        if run.first_rewards:
            result.details['first_rewards'] = run.first_rewards
        return result

    def start(self, s, run):
        config = self.settings
        dungeon = run.dungeon_title or config.dungeon
        if dungeon in WEEKLY_DUNGEONS:
            if weekly_title(s.tick) != dungeon:
                yield from navigate(s, self.navigator, Scene.SECRET_SELECT, config.wait_timeout_ms)
                yield from enter_race(s, config.wait_timeout_ms, dungeon)
        elif dungeon != SECRET_AUTO_DUNGEON:
            if normal_title(s.tick) != dungeon or not self.challenge_page(s.tick):
                yield from navigate(s, self.navigator, Scene.SECRET_SELECT, config.wait_timeout_ms)
                yield from enter_dungeon(s, dungeon, config.wait_timeout_ms)
        elif config.floor and not self.challenge_page(s.tick):
            yield from navigate(s, self.navigator, Scene.SECRET, config.wait_timeout_ms)
        if dungeon != SECRET_AUTO_DUNGEON or config.floor or weekly_title(s.tick):
            if not (yield from wait_for(s, lambda tick: self.challenge_page(tick)
                                        and (weekly_title(tick) or normal_title(tick)), 4000)):
                raise RuntimeError('未确认秘闻挑战页的副本名称或竞速标记')
            race = in_secret_race(s.tick)
            run.dungeon_title = weekly_title(s.tick) or normal_title(s.tick)
            if dungeon != SECRET_AUTO_DUNGEON:
                self.verify_dungeon(s.tick, dungeon)
            if config.floor:
                if race:
                    yield from calibrate_race(s, config.wait_timeout_ms)
                yield from select_floor(s, config.floor, config.wait_timeout_ms, race=race and config.floor <= 10)
            suffix = f'第 {config.floor} 层' if config.floor else '跟随游戏层数'
            explain(s.tick, f'已确认秘闻「{run.dungeon_title}」 · {suffix}',
                    secret_dungeon=run.dungeon_title, secret_floor=config.floor)
        if config.preset_enabled:
            if not s.tick.match(locator('secret_challenge', '秘闻式神录')):
                yield from wait_for(s, lambda tick: bool(tick.match(locator('secret_challenge', '秘闻式神录'))), 1500)
        if not (config.preset_enabled and s.tick.match(locator('secret_challenge', '秘闻式神录'))):
            return (yield from super().start(s, run))
        run.roster_preset = yield from equip_roster_preset(s, config.preset, config.wait_timeout_ms)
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
        actual = weekly_title(tick) or normal_title(tick)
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
            title = weekly_title(tick) or normal_title(tick)
        selection = super().observe_challenge(tick)
        if title is not None:
            wanted = run.requested_floor or self.settings.floor
            floor = selected_race_floor(tick) if title == SECRET_CURRENT_RACE and wanted != 11 else selected_floor(tick)
            if wanted and floor != wanted:
                raise RuntimeError(f'秘闻开打前未确认第 {wanted} 层')
            if title in WEEKLY_DUNGEONS or title in DUNGEON_ORDER:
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
        climbing = not config.floor and run.dungeon_title in WEEKLY_DUNGEONS
        run.requested_floor = run.completed + 1 if climbing else config.floor
        if climbing and run.requested_floor > (10 if config.stop_after_floor_10 else 11):
            run.reason = f'已完成{run.dungeon_title}第 {run.completed} 层'
            return self.cleanup
        if run.dungeon_title is not None and run.completed < config.times:
            yield from wait_for(s, lambda tick: bool(weekly_title(tick) or normal_title(tick)), 2000)
            self.verify_dungeon(s.tick, run.dungeon_title)
            if run.requested_floor:
                yield from select_floor(s, run.requested_floor, config.wait_timeout_ms,
                                        race=run.dungeon_title == SECRET_CURRENT_RACE and run.requested_floor <= 10)
            if config.boss_floor_preset and run.requested_floor >= config.boss_floor_from and not run.boss_preset_ready:
                run.roster_preset = yield from equip_roster_preset(s, config.boss_floor_preset, config.wait_timeout_ms)
                if s.tick.match(locator('secret_challenge', '秘闻上锁')):
                    yield from require_transition(s, 'secret_challenge', '秘闻上锁', lambda t: t.match(locator('secret_challenge', '秘闻解锁')))
                run.deployed = False
                run.applied_preset = None
                run.boss_preset_ready = True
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
        if next_phase == self.battle and run.completed < config.times and spec.preemptible:
            suspended = s.tick.context.excluded_seconds
            yield YIELD
            if s.tick.context.excluded_seconds != suspended:
                run.next_challenge = None
                run.deployed = False
                run.applied_preset = None
                run.roster_preset = None
                run.boss_preset_ready = False
                return self.start
        return next_phase

    def make_hook(self):
        return SecretHook(Marking(self.settings.mark, self.settings.mark_position), self.last_run, self.settings.wait_timeout_ms)
