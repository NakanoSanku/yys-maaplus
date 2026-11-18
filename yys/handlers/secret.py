"""秘闻副本剧情、战斗标记与奖励分享。"""
from dataclasses import dataclass

from maaplus import CONTINUE
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

from ..logic import explain
from ..routes import secret_story
from ..steps import (
    apply_preset_souls, find_preset_label, Marking, now, Outcome, preset_area, preset_row_marker,
    select_preset_group, select_preset_team, step, switch_buffs, wait_for,
)
from ..ui import any_hit, click, locator
from .common import press
from .dungeon import challenge, challenge_button, DungeonHandler, DungeonRun, Hook, lock, Phase


ROSTER = '式神录队伍预设'
READY = '备战预设滑块'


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


def equip_roster_preset(s, value):
    group, team = value.split('/', 1)
    yield from press(s, 'secret_challenge', '秘闻式神录')
    yield from press(s, 'preset', '式神录预设')
    yield from s.wait(locator('preset', ROSTER))
    yield from select_preset_group(s, group, prefix='式神录', panel_key=ROSTER)
    label = yield from find_preset_label(s, '式神录预设队名', team, scrolls=10, panel_key=ROSTER)
    soul = preset_row_marker(s.tick, '式神录御魂快捷更换', label)
    if soul is None:
        raise RuntimeError(f'式神录未识别到「{team}」同排的御魂更换按钮')
    yield from apply_preset_souls(s, soul, value, panel_key=ROSTER)
    explain(s.tick, f'已确认秘闻预设御魂 · {value}')
    yield from press(s, 'preset', '式神录返回')
    yield from s.wait(locator('secret_challenge', '秘闻式神录'))


def deploy_ready_preset(s, value):
    group, team = value.split('/', 1)
    slider = locator('preset', READY)
    yield from press(s, 'preset', '备战预设灯笼')
    yield from s.wait(slider)
    yield from select_preset_group(s, group, prefix='备战', panel_key=READY)
    yield from select_preset_team(s, team, prefix='备战', panel_key=READY)
    yield from press(s, 'preset', '备战预设出战')
    if not (yield from wait_for(s, lambda tick: not tick.match(slider))):
        raise TimeoutError('秘闻出战后备战预设面板未关闭')

    # In the preparation screen the game marks the saved roster with crossed swords.
    # The purple selection border alone only previews the team.
    yield from press(s, 'preset', '备战预设灯笼')
    yield from s.wait(slider)
    label = yield from find_preset_label(s, '备战预设队名', team, scrolls=10, panel_key=READY)
    selected = preset_row_marker(s.tick, '备战选中队伍边框', label)
    marked = s.tick.match(locator('preset', '备战预设已出战'))
    if not selected or (marked and not preset_row_marker(s.tick, '备战预设已出战', label)):
        raise RuntimeError(f'未确认秘闻备战的「{team}」已出战')
    portraits = ()
    if not marked:
        # When the next floor retains the same formation, the red badge may be absent.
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
    explain(s.tick, f'已确认秘闻预设出战 · {value}', evidence=source)


@dataclass
class SecretRun(DungeonRun):
    gear_verified: bool = False
    deployed: bool = False
    formation_locked: bool = False


class SecretHook:
    def __init__(self, marking, run, preset):
        self.marking = marking
        self.formation = run
        self.preset = preset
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
        if phase is Phase.START and run.gear_verified and not run.deployed:
            if s.tick.match(locator('preset', '备战预设灯笼')):
                yield from deploy_ready_preset(s, self.preset)
                run.deployed = True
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

    def start(self, s, run):
        config = self.settings
        if not (config.preset_enabled and '/' in config.preset
                and s.tick.match(locator('secret_challenge', '秘闻式神录'))):
            return (yield from super().start(s, run))
        yield from equip_roster_preset(s, config.preset)
        run.gear_verified = True
        if click(s.tick, 'secret_challenge', '秘闻上锁'):
            yield CONTINUE
        yield from s.wait(locator('secret_challenge', '秘闻解锁'))
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        return self.battle

    def challenge_page(self, tick):
        return challenge_button(tick, 'secret_challenge', ('体力挑战',)) or super().challenge_page(tick)

    def engage(self, s):
        if s.tick.match(locator('secret_challenge', '体力挑战')):
            return challenge(s, 'secret_challenge', ('体力挑战',))
        return super().engage(s)

    def battle(self, s, run):
        config, spec = self.settings, self.spec
        if config.lock_team and run.deployed and not run.formation_locked:
            yield from lock(s, spec.group, spec.unlocked, spec.locked, config.wait_timeout_ms)
            run.formation_locked = True
        return (yield from super().battle(s, run))

    def make_hook(self):
        return SecretHook(Marking(self.settings.mark, self.settings.mark_position), self.last_run, self.settings.preset)
