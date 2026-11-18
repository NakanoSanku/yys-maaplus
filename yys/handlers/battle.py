"""Four solo modes share the same explicit battle lifecycle, not boolean flags."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import auto, Enum
from maaplus import CONTINUE, DONE, script, YIELD
from ..logic import PhaseTeller
from ..steps import (
    auto_battle_step,
    lock_team_step,
    make_buff_script,
    now,
    Outcome,
    prepare_step,
    resumed,
    round_boundary,
    StableButton,
    step as settlement_step,
)
from ..ui import click, click_any, GROUPS, locator


# ── 战斗准备 ────────────────────────────────────────────────────
# 副本选择是有限流程，和重复战斗状态机分开。

def click_config(session, group, key, timeout):
    yield from session.wait(locator(group, key), timeout=timeout)
    click(session.tick, group, key)
    yield


def make_setup(kind, settings):
    @script(default_timeout=settings.wait_timeout_ms)
    def setup(session):
        if kind == 'sougenbi':
            yield from click_config(session, '业原火', '选择' + settings.formation, settings.wait_timeout_ms)
            yield from session.wait(locator('sougenbi_challenge', '业原火式神录'))
        elif kind == 'spirit':
            level = ('一', '二', '三')[settings.difficulty - 1]
            # Source clicked twice without validating. Require its existing selected-color evidence.
            for _ in range(2):
                yield from click_config(session, '御灵', '选择御灵' + level + '层', settings.wait_timeout_ms)
            yield from session.wait(locator('御灵', '御灵' + level + '层_已选择'))
        elif kind == 'awakening':
            data = GROUPS['觉醒副本'].DATA
            top = settings.difficulty <= 6
            swipe = data['层数列表下拉' if top else '层数列表上拉']
            for _ in range(2):
                yield from session.wait(locator('awakening_challenge', '觉醒挑战界面'))
                if not session.tick.swipe([tuple(swipe[:2]), tuple(swipe[2:4])], duration=swipe[4]):
                    raise RuntimeError('觉醒层数列表滑动失败')
                yield
                yield from session.sleep(1000)
            x, y, right, bottom = data['层数顶部点击区域' if top else '层数底部点击区域'][str(settings.difficulty)]
            if not session.tick.click_area((x, y, right-x, bottom-y)):
                raise RuntimeError('觉醒层数点击失败')
            yield
            yield from session.wait(locator('awakening_challenge', '觉醒挑战界面'))
            # Legacy has no selected-level locator. This confirmation verifies page only.
    return setup


# ── 主循环 ──────────────────────────────────────────────────────

log = logging.getLogger(__name__)


class Phase(Enum):
    CONFIGURE = auto()
    LOCK = auto()
    BUFF = auto()
    SAFE = auto()
    START = auto()
    STARTING = auto()
    BATTLE = auto()
    SETTLEMENT = auto()
    FAILED_SETTLEMENT = auto()
    CLEANUP = auto()
    FINISHED = auto()


class BattleFailed(RuntimeError):
    pass


@dataclass
class BattleRun:
    phase: Phase = Phase.CONFIGURE
    completed: int = 0
    since: float = 0
    error: str | None = None
    scripts: dict = field(default_factory=dict)
    yielded: bool = False
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)


class BattleHandler:
    def __init__(self, spec, settings):
        self.spec = spec
        self.settings = settings
        self.last_run = None
        self._tell = PhaseTeller(self._describe)

    def _describe(self, run, phase):
        s, name = self.settings, self.spec.name
        if phase is Phase.CONFIGURE:
            return f'{name}：确认挑战页的设置（第 {run.completed + 1}/{s.times} 次之前）'
        if phase is Phase.LOCK:
            return '锁定阵容（lock_team 开启时，防止误换式神）' if s.lock_team else ''
        if phase is Phase.BUFF:
            buffs = '、'.join(map(str, s.buffs)) if s.buffs else ''
            return f'开启加成：{buffs}' if buffs else '没有配置加成，跳过'
        if phase is Phase.START:
            return f'点「挑战」开始第 {run.completed + 1}/{s.times} 次（丢点击或没票都不会重复点）'
        if phase is Phase.STARTING:
            return '等进入战斗：准备阶段按钮稳定后点「准备」'
        if phase is Phase.BATTLE:
            return '战斗中，保持自动战斗'
        if phase is Phase.SETTLEMENT:
            return f'胜利，点掉结算；完成 {run.completed + 1}/{s.times} 次后决定是否继续'
        if phase is Phase.FAILED_SETTLEMENT:
            return '检测到失败结算：之后不再挑战，收尾后报错'
        if phase is Phase.CLEANUP:
            return f'收尾：关闭开启过的加成（完成 {run.completed}/{s.times} 次）'
        if phase is Phase.FINISHED:
            return f'{name}结束：完成 {run.completed}/{s.times} 次'
        return ''

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        result = self._tick(tick)
        self._tell(tick, tick.state['battle'])
        return result

    def _tick(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = BattleRun(since=now(tick))
        run = tick.state['battle']
        self.last_run = run
        resumed(run, tick)
        if tick.state.pop('recovered_to_home', False):
            # Preserve confirmed completions; interrupted battles have no trusted result.
            run.scripts.clear()
            run.enter(Phase.CONFIGURE, tick)
        if run.phase is Phase.FINISHED:
            return DONE
        if run.phase is Phase.CLEANUP:
            return self._cleanup(tick, run)
        self._check_deadline(tick, run)
        if self._handle_result(tick, run):
            return CONTINUE
        handlers = {
            Phase.CONFIGURE: self._configure,
            Phase.LOCK: self._lock,
            Phase.BUFF: self._buff,
            Phase.SAFE: self._safe,
            Phase.START: self._start,
            Phase.STARTING: self._starting,
            Phase.BATTLE: self._battle,
            Phase.SETTLEMENT: self._settlement,
            Phase.FAILED_SETTLEMENT: self._failed_settlement,
        }
        if run.phase in (Phase.LOCK, Phase.SAFE, Phase.START) and not self.spec.on_page(tick):
            return CONTINUE
        return handlers[run.phase](tick, run)

    def _check_deadline(self, tick, run):
        limit = (self.settings.battle_timeout_ms if run.phase is Phase.BATTLE
                 else self.settings.wait_timeout_ms)
        if now(tick) - run.since > limit:
            raise TimeoutError(
                f'{self.spec.name}: {run.phase.name} 超过 {limit}ms；加成状态未确认，请人工检查'
            )

    def _handle_result(self, tick, run):
        outcome = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
        if outcome is Outcome.FAILURE:
            run.error = f'{self.spec.name}: 检测到失败结算，停止后续挑战'
            if run.phase is not Phase.FAILED_SETTLEMENT:
                run.enter(Phase.FAILED_SETTLEMENT, tick)
        elif outcome is Outcome.SUCCESS:
            if run.phase in (Phase.STARTING, Phase.BATTLE):
                run.enter(Phase.SETTLEMENT, tick)
            # Clear orphan results without claiming a completion.
        return outcome is not Outcome.NONE

    def _configure(self, tick, run):
        if self.spec.key == 'solo' and not self.spec.on_page(tick):
            raise BattleFailed('单人副本需要先停在支持的挑战页；不自动导航或恢复入口')
        handler = run.scripts.setdefault('setup', make_setup(self.spec.key, self.settings))
        if handler(tick) is DONE:
            run.enter(Phase.LOCK, tick)
        return CONTINUE

    def _lock(self, tick, run):
        if self.settings.lock_team and lock_team_step(
            tick, self.spec.group, self.spec.unlocked, self.spec.locked
        ):
            return CONTINUE
        run.enter(Phase.BUFF, tick)
        return CONTINUE

    def _buff(self, tick, run):
        handler = run.scripts.setdefault(
            'on', make_buff_script(self.settings.buffs, True, self.settings.wait_timeout_ms)
        )
        if handler(tick) is DONE:
            run.enter(Phase.START, tick)
        return CONTINUE

    def _safe(self, tick, run):
        run.enter(Phase.CONFIGURE, tick)
        return round_boundary(run, self.spec)

    def _start(self, tick, run):
        if click_any(tick, self.spec.group, self.spec.challenges):
            run.enter(Phase.STARTING, tick)
        return CONTINUE

    def _starting(self, tick, run):
        return self._battle(tick, run)

    def _battle(self, tick, run):
        if prepare_step(tick, run.prepare, self.settings.prepare_stable_ms):
            if run.phase is Phase.STARTING:
                run.enter(Phase.BATTLE, tick)
            return CONTINUE
        if tick.match(locator('battle', '准备_检测在战斗场景')):
            if run.phase is Phase.STARTING:
                run.enter(Phase.BATTLE, tick)
        auto_battle_step(tick, run.auto)
        # Never repeat a challenge click when a tap is lost or a ticket is missing.
        return CONTINUE

    def _settlement(self, tick, run):
        if not self.spec.on_page(tick):
            return CONTINUE
        if run.phase is Phase.SETTLEMENT:
            run.completed += 1
            log.info('%s 完成 %s/%s', self.spec.name, run.completed, self.settings.times)
        if run.error or run.completed >= self.settings.times:
            run.enter(Phase.CLEANUP, tick)
        else:
            run.scripts.clear()
            run.enter(Phase.SAFE, tick)
        return CONTINUE

    def _failed_settlement(self, tick, run):
        return self._settlement(tick, run)

    def _cleanup(self, tick, run):
        handler = run.scripts.setdefault(
            'off', make_buff_script(self.settings.buffs, False, self.settings.wait_timeout_ms)
        )
        if handler(tick) is not DONE or not self.spec.on_page(tick):
            return CONTINUE
        run.enter(Phase.FINISHED, tick)
        if run.error:
            raise BattleFailed(run.error)
        return DONE
