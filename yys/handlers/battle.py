"""Shared lifecycle for solo battles."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import auto, Enum
from maaplus import CONTINUE, DONE, script
from ..steps import (
    auto_battle_step,
    lock_team_step,
    make_buff_script,
    now,
    optional_step,
    Outcome,
    prepare_step,
    resumed,
    round_boundary,
    StableButton,
    step as settlement_step,
)
from ..ui import click, click_any, locator


# ── 战斗准备 ────────────────────────────────────────────────────
# 副本选择是有限流程，和重复战斗状态机分开。

def click_config(session, group, key, timeout):
    yield from session.wait(locator(group, key), timeout=timeout)
    click(session.tick, group, key)
    yield


# ── 主循环 ──────────────────────────────────────────────────────

class Phase(Enum):
    CONFIGURE = auto()
    PRESET = auto()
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
    preset_applied: bool = False
    suspended_seconds_at_preset: float = 0
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)


class BattleHandler:
    configure_challenge = None

    def __init__(self, spec, settings):
        self.spec = spec
        self.settings = settings
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        return self._tick(tick)

    def _tick(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = BattleRun(since=now(tick))
        run = tick.state['battle']
        self.last_run = run
        resumed(run, tick)
        if tick.state.pop('recovered_to_home', False):
            # Preserve confirmed completions; interrupted battles have no trusted result.
            run.scripts.clear()
            tick.state.pop('preset_application', None)
            run.preset_applied = False
            run.enter(Phase.CONFIGURE, tick)
        if run.phase is Phase.FINISHED:
            return DONE
        if run.phase is Phase.CLEANUP:
            return self._cleanup(tick, run)
        self._check_deadline(tick, run)
        if self._handle_result(tick, run):
            return CONTINUE
        if tick.state.get('battle_ended_offline'):
            if run.phase not in (Phase.STARTING, Phase.BATTLE):
                tick.state.pop('battle_ended_offline')
            elif self.spec.on_page(tick):
                tick.state.pop('battle_ended_offline')
                run.error = f'{self.spec.name}: 断线期间战斗已结束，返回挑战页后未见结算'
                run.enter(Phase.CLEANUP, tick)
                return CONTINUE
        handlers = {
            Phase.CONFIGURE: self._configure,
            Phase.PRESET: self._preset,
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
        if run.preset_applied and run.suspended_seconds_at_preset != tick.context.excluded_seconds:
            # An intervening task can equip another preset while this one yields the screen.
            tick.state.pop('preset_application', None)
            run.preset_applied = False
        if self.configure_challenge is not None:
            setup = run.scripts.get('setup')
            if setup is None:
                setup = script(self.configure_challenge, default_timeout=self.settings.wait_timeout_ms)
                run.scripts['setup'] = setup
            if setup(tick) is not DONE:
                return CONTINUE
        needs_preset = getattr(self.settings, 'preset_enabled', False) and not run.preset_applied
        run.enter(Phase.PRESET if needs_preset else Phase.LOCK, tick)
        return CONTINUE

    def _preset(self, tick, run, *, entry=None):
        if optional_step(tick, self.settings, entry=entry):
            run.preset_applied = True
            run.suspended_seconds_at_preset = tick.context.excluded_seconds
            run.enter(Phase.LOCK, tick)
        return CONTINUE

    def _lock(self, tick, run):
        if self.settings.lock_team and lock_team_step(
            tick, self.spec.group, self.spec.unlocked, self.spec.locked
        ):
            return CONTINUE
        if self.settings.buffs:
            run.enter(Phase.BUFF, tick)
            return CONTINUE
        # This frame has confirmed the challenge page and needed no lock input.
        run.enter(Phase.START, tick)
        return self._start(tick, run)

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
