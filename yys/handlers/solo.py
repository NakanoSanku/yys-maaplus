"""单人副本支持当前挑战页和指定的八岐大蛇关卡。"""
from dataclasses import dataclass

from maaplus import CONTINUE, script
from ..dungeon_choices import OROCHI_STAGE_ROWS, SOLO_CURRENT_PAGE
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


@dataclass
class SoloRun(BattleRun):
    reopened_for_lock: bool = False


class SoloHandler(BattleHandler):
    run_type = SoloRun

    def __init__(self, spec, settings, navigator=None):
        super().__init__(spec, settings)
        self.navigator = navigator
        self.soul_stage = getattr(settings, 'soul_stage', SOLO_CURRENT_PAGE)
        self.soul_row = OROCHI_STAGE_ROWS.get(self.soul_stage)
        if self.soul_row is None:
            self.configure_challenge = None

    def _configure(self, tick, run):
        if self.soul_row is None and not self.spec.on_page(tick):
            raise BattleFailed('单人副本需要先停在支持的挑战页；不自动导航或恢复入口')
        return super()._configure(tick, run)

    def configure_challenge(self, session):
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
        if (self.soul_row is not None and self.settings.lock_team and run.preset_applied
                and not run.reopened_for_lock and on_orochi_tab(tick)
                and not any_hit(tick, self.spec.group, self.spec.locked + self.spec.unlocked)):
            # Deploying a preset can hide the formation controls until the challenge page is reopened.
            if now(tick) - run.since >= 1200:
                run.reopened_for_lock = True
                run.scripts['setup'] = script(self._reopen_challenge, default_timeout=self.settings.wait_timeout_ms)
                run.enter(Phase.CONFIGURE, tick)
                explain(tick, '出战后未见阵容锁，重新进入八岐大蛇挑战页')
            return CONTINUE
        return super()._lock(tick, run)

    def _start(self, tick, run):
        if self.soul_row is None:
            return super()._start(tick, run)
        target = f'八岐大蛇 · {self.soul_stage}'
        if not soul_stage_ready(tick, self.soul_row):
            return self._retry_challenge_selection(tick, run, target, soul_stage=self.soul_stage)
        result = super()._start(tick, run, soul_stage=self.soul_stage)
        if run.phase is Phase.STARTING and not run.completed:
            explain(tick, f'已确认「{target}」', soul_stage=self.soul_stage)
        return result
