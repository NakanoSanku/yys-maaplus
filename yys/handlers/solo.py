"""Select verified solo dungeon floors or run the current challenge page."""
from dataclasses import dataclass, replace

from maaplus import CONTINUE, script
from ..dungeon_choices import OROCHI_STAGE_ROWS, SOLO_CURRENT_PAGE, SOLO_SEA_AND_SUN_STAGES
from ..logic import explain
from ..navigation import Scene
from ..steps import challenge_row_selected, now, ocr_rows, stable_row, unique_text_row, wait_for
from ..ui import any_hit
from ..ui.challenge_tabs import CHALLENGE_TAB_AREAS
from ..ui.screens.soul.solo_challenge import SoloChallengeUI
from ..ui.screens.soul.soul_selection import OROCHI_CARD_AREA, SoulSelectionUI
from .battle import BattleFailed, BattleHandler, BattleRun, Phase
from .common import navigate


OROCHI_ROW_ORDER = {label: index for index, label in enumerate((*OROCHI_STAGE_ROWS.values(), '虚无'))}
SEA_AND_SUN_UI = {
    '永生之海': (3, SoulSelectionUI.魂海卡片, SoloChallengeUI.魂海副本标题, SoloChallengeUI.魂海已选),
    '日轮之陨': (2, SoulSelectionUI.日轮卡片, SoloChallengeUI.日轮副本标题, SoloChallengeUI.日轮已选),
}
SEA_AND_SUN_CHALLENGE = '指定魂本单人挑战'


def on_orochi_tab(tick):
    return bool(tick.match(SoulSelectionUI.御魂页标题) and tick.match(SoloChallengeUI.八岐大蛇已选))


def orochi_rows(tick):
    return ocr_rows(tick.match(SoloChallengeUI.御魂层数列表)) if on_orochi_tab(tick) else ()


def soul_stage_ready(tick, label):
    row = unique_text_row(orochi_rows(tick), label)
    return (challenge_row_selected(tick, row, SoloChallengeUI.选中层数色带)
            and bool(tick.match(SoloChallengeUI.单人御魂觉醒)))


def open_orochi(session, navigator, timeout):
    if not session.tick.match(SoulSelectionUI.御魂页标题):
        yield from navigate(session, navigator, Scene.SOUL_SELECTION, timeout)
    for _ in range(2):
        tick = session.tick
        if on_orochi_tab(tick):
            return
        if tick.match(SoulSelectionUI.御魂选择界面):
            area = OROCHI_CARD_AREA
        elif tick.match(SoulSelectionUI.御魂页标题) and tick.match(SoulSelectionUI.业原火页签):
            area = CHALLENGE_TAB_AREAS[0]
        else:
            raise BattleFailed('未识别到八岐大蛇入口')
        if not tick.click_area(area):
            raise BattleFailed('点击八岐大蛇入口失败')
        yield CONTINUE
        if (yield from wait_for(session, on_orochi_tab, 3000)):
            return
    raise TimeoutError('八岐大蛇页签未出现选中标记')


def find_soul_row(session, label):
    target = OROCHI_ROW_ORDER[label]
    scrolled = False
    swipes = 0
    started = now(session.tick)
    while swipes < 6 and now(session.tick) - started < 12000:
        tick = session.tick
        rows = orochi_rows(tick)
        row = unique_text_row(rows, label)
        if row is not None:
            if not scrolled:
                return row
            settled = yield from stable_row(session, lambda frame: unique_text_row(orochi_rows(frame), label), 2000)
            if settled is not None:
                return settled
            tick = session.tick
            rows = orochi_rows(tick)
        visible = [OROCHI_ROW_ORDER[text] for text, _ in rows if text in OROCHI_ROW_ORDER]
        if visible:
            earlier = target < min(visible)
            distance = min(visible) - target if earlier else target - max(visible)
            if distance > 0:
                length = min(465, 70 + 88 * distance)
                start, end = (185, 185 + length) if earlier else (650, 650 - length)
                if not tick.swipe([(165, start), (165, end)], duration=450):
                    raise BattleFailed('八岐大蛇层数列表滑动失败')
                scrolled = True
                swipes += 1
                yield CONTINUE
                yield from wait_for(session, lambda frame: bool(orochi_rows(frame)), 1500)
                continue
        yield CONTINUE
    raise BattleFailed(f'八岐大蛇列表未识别到「{label}」')


def select_soul_stage(session, label):
    for _ in range(2):
        if soul_stage_ready(session.tick, label):
            return
        row = yield from find_soul_row(session, label)
        if not challenge_row_selected(session.tick, row, SoloChallengeUI.选中层数色带):
            if not session.tick.click_area(row):
                raise BattleFailed(f'选择八岐大蛇「{label}」失败')
            yield CONTINUE
        if (yield from wait_for(session, lambda tick: soul_stage_ready(tick, label), 2500)):
            return
    raise BattleFailed(f'八岐大蛇「{label}」未出现可挑战的选中状态，请检查解锁进度')


def on_sea_or_sun_tab(tick, dungeon):
    _, _, title, selected = SEA_AND_SUN_UI[dungeon]
    return bool(tick.match(title) and tick.match(selected) and tick.match(SoulSelectionUI.御魂页标题))


def sea_or_sun_floor(tick, dungeon, label):
    if not on_sea_or_sun_tab(tick, dungeon):
        return None
    return unique_text_row(ocr_rows(tick.match(SoloChallengeUI.魂海日轮层数列表)), label)


def sea_or_sun_ready(tick, dungeon, label):
    row = sea_or_sun_floor(tick, dungeon, label)
    return (challenge_row_selected(tick, row, SoloChallengeUI.选中层数色带)
            and bool(tick.match(SoloChallengeUI.指定魂本单人挑战)))


def open_sea_or_sun(session, navigator, timeout, dungeon):
    index, entry, _, _ = SEA_AND_SUN_UI[dungeon]

    def entrance(tick):
        if tick.match(SoulSelectionUI.御魂选择界面):
            return tick.match(entry).box
        if tick.match(SoulSelectionUI.御魂页标题) and tick.match(SoulSelectionUI.业原火页签):
            return CHALLENGE_TAB_AREAS[index]
        return None

    if not session.tick.match(SoulSelectionUI.御魂页标题):
        yield from navigate(session, navigator, Scene.SOUL_SELECTION, timeout)
    for _ in range(2):
        if on_sea_or_sun_tab(session.tick, dungeon):
            return
        # The shared title and back arrow appear before the four entrance cards settle.
        area = yield from stable_row(session, entrance, min(timeout, 5000))
        if not area or not session.tick.click_area(area):
            raise BattleFailed(f'未确认「{dungeon}」入口')
        yield CONTINUE
        if (yield from wait_for(session, lambda frame: on_sea_or_sun_tab(frame, dungeon), 3000)):
            return
    raise TimeoutError(f'「{dungeon}」页签未确认选中')


def select_sea_or_sun_floor(session, dungeon, label):
    for _ in range(2):
        if sea_or_sun_ready(session.tick, dungeon, label):
            return
        row = yield from stable_row(session, lambda tick: sea_or_sun_floor(tick, dungeon, label), 3500)
        if row is None:
            break
        if not challenge_row_selected(session.tick, row, SoloChallengeUI.选中层数色带):
            if not session.tick.click_area(row):
                raise BattleFailed(f'无法选择「{dungeon} · {label}」')
            yield CONTINUE
        if (yield from wait_for(session, lambda tick: sea_or_sun_ready(tick, dungeon, label), 2500)):
            return
    raise BattleFailed(f'未确认「{dungeon} · {label}」可以单人挑战')


@dataclass
class SoloRun(BattleRun):
    reopened_for_lock: bool = False


class SoloHandler(BattleHandler):
    run_type = SoloRun

    def __init__(self, spec, settings, navigator=None):
        self.soul_stage = getattr(settings, 'soul_stage', SOLO_CURRENT_PAGE)
        self.sea_or_sun = SOLO_SEA_AND_SUN_STAGES.get(self.soul_stage)
        if self.sea_or_sun:
            spec = replace(spec, challenges=(SEA_AND_SUN_CHALLENGE,),
                           unlocked=('魂海日轮阵容解锁',), locked=('魂海日轮阵容上锁',))
        super().__init__(spec, settings)
        self.navigator = navigator
        self.soul_row = OROCHI_STAGE_ROWS.get(self.soul_stage)
        if self.soul_row is None and self.sea_or_sun is None:
            self.configure_challenge = None

    def _configure(self, tick, run):
        if self.configure_challenge is None and not self.spec.on_page(tick):
            raise BattleFailed('单人副本需要先停在支持的挑战页；不自动导航或恢复入口')
        return super()._configure(tick, run)

    def configure_challenge(self, session):
        if self.sea_or_sun:
            dungeon, label = self.sea_or_sun
            yield from open_sea_or_sun(session, self.navigator, self.settings.wait_timeout_ms, dungeon)
            yield from select_sea_or_sun_floor(session, dungeon, label)
            return
        yield from open_orochi(session, self.navigator, self.settings.wait_timeout_ms)
        yield from select_soul_stage(session, self.soul_row)

    def _reopen_challenge(self, session):
        yield from navigate(session, self.navigator, Scene.EXPLORE, self.settings.wait_timeout_ms)
        yield from self.configure_challenge(session)

    def _preset(self, tick, run):
        result = super()._preset(tick, run)
        if run.phase is Phase.LOCK:
            run.reopened_for_lock = False
        return result

    def _lock(self, tick, run):
        if (self.settings.lock_team and run.preset_applied and not run.reopened_for_lock
                and (on_sea_or_sun_tab(tick, self.sea_or_sun[0]) if self.sea_or_sun
                     else self.soul_row is not None and on_orochi_tab(tick))
                and not any_hit(tick, self.spec.group, self.spec.locked + self.spec.unlocked)):
            # Deploying a preset can hide the formation controls until the challenge page is reopened.
            if now(tick) - run.since >= 1200:
                run.reopened_for_lock = True
                run.scripts['setup'] = script(self._reopen_challenge, default_timeout=self.settings.wait_timeout_ms)
                run.enter(Phase.CONFIGURE, tick)
                name = self.sea_or_sun[0] if self.sea_or_sun else '八岐大蛇'
                explain(tick, f'出战后未见阵容锁，重新进入{name}挑战页')
            return CONTINUE
        return super()._lock(tick, run)

    def _start(self, tick, run):
        if self.sea_or_sun:
            if not sea_or_sun_ready(tick, *self.sea_or_sun):
                return self._retry_challenge_selection(tick, run, self.soul_stage)
            return super()._start(tick, run, soul_stage=self.soul_stage)
        if self.soul_row is None:
            return super()._start(tick, run)
        target = f'八岐大蛇 · {self.soul_stage}'
        if not soul_stage_ready(tick, self.soul_row):
            return self._retry_challenge_selection(tick, run, target, soul_stage=self.soul_stage)
        result = super()._start(tick, run, soul_stage=self.soul_stage)
        if run.phase is Phase.STARTING and not run.completed:
            explain(tick, f'已确认「{target}」', soul_stage=self.soul_stage)
        return result
