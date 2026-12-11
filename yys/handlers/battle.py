"""Shared lifecycle for solo battles."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import auto, Enum
from maaplus import CONTINUE, DONE, script
from ..logic import explain
from ..steps import auto_battle_step, lock_team_step, make_buff_script, now, Outcome, prepare_step, resumed, round_boundary, StableButton, step as settlement_step
from ..presets import optional_step
from ..ui import click_any, locator


# ── 主循环 ──────────────────────────────────────────────────────

class Phase(Enum):
    CONFIGURE = auto()
    PRESET = auto()
    LOCK = auto()
    BUFF = auto()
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
    defeats: int = 0
    since: float = 0
    error: str | None = None
    scripts: dict = field(default_factory=dict)
    yielded: bool = False
    preset_applied: bool = False
    retried_selection: bool = False
    cleanup_at_home: bool = False
    suspended_seconds_at_preset: float = 0
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)
    pending_challenge: dict[str, str | int] | None = None
    confirmed_challenge: dict[str, str | int] | None = None

    def enter(self, phase, tick):
        if self.phase is Phase.STARTING:
            if phase in (Phase.BATTLE, Phase.SETTLEMENT, Phase.FAILED_SETTLEMENT):
                self.confirmed_challenge = self.pending_challenge
            self.pending_challenge = None
        self.phase = phase
        self.since = now(tick)


class BattleHandler:
    # Setup scripts yield after input and finish on the frame confirming the configuration.
    configure_challenge = None
    run_type = BattleRun

    def __init__(self, spec, settings):
        self.spec = spec
        self.settings = settings
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    @property
    def current_phase(self):
        run = self.last_run
        return run.phase.name if run is not None and run.phase is not Phase.FINISHED else None

    def __call__(self, tick):
        return self._tick(tick)

    def _tick(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = self.run_type(since=now(tick))
        run = tick.state['battle']
        self.last_run = run
        resumed(run, tick)
        if run.phase is Phase.FINISHED:
            tick.state.pop('recovered_to_home', None)
            return DONE
        if tick.state.pop('recovered_to_home', False):
            # Preserve confirmed completions; interrupted battles have no trusted result.
            run.scripts.clear()
            tick.state.pop('preset_application', None)
            run.preset_applied = False
            run.retried_selection = False
            if (run.phase in (Phase.CLEANUP, Phase.FAILED_SETTLEMENT) or run.error
                    or run.completed >= self.settings.times):
                run.cleanup_at_home = True
                run.enter(Phase.CLEANUP, tick)
            else:
                run.enter(Phase.CONFIGURE, tick)
        if run.phase is Phase.CLEANUP:
            self._check_deadline(tick, run)
            if self._handle_result(tick, run):
                return CONTINUE
            return self._cleanup(tick, run)
        waiting_for_entry = run.phase is Phase.STARTING
        if not waiting_for_entry:
            self._check_deadline(tick, run)
        if self._handle_result(tick, run):
            if run.phase is Phase.STARTING:
                self._check_deadline(tick, run)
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
            Phase.START: self._start,
            Phase.STARTING: self._starting,
            Phase.BATTLE: self._battle,
            Phase.SETTLEMENT: self._settlement,
            Phase.FAILED_SETTLEMENT: self._failed_settlement,
        }
        if run.phase in (Phase.LOCK, Phase.START) and not self.spec.on_page(tick):
            return CONTINUE
        outcome = handlers[run.phase](tick, run)
        if waiting_for_entry and run.phase is Phase.STARTING:
            self._check_deadline(tick, run)
        return outcome

    def _check_deadline(self, tick, run):
        limit = (self.settings.battle_timeout_ms if run.phase is Phase.BATTLE
                 else self.settings.wait_timeout_ms)
        since = run.since
        if run.phase is Phase.STARTING:
            limit = getattr(self.settings, 'start_wait_seconds', 0) * 1000 or limit
        elif run.phase is Phase.PRESET:
            since = max(since, tick.state.get('preset_application', {}).get('last_confirmed_at', since))
        if now(tick) - since > limit:
            if run.phase is Phase.STARTING:
                raise TimeoutError(f'{self.spec.name}：点击挑战后 {limit / 1000:g} 秒内未确认入战')
            message = f'{self.spec.name}: {run.phase.name} 超过 {limit}ms'
            if run.phase is Phase.PRESET:
                message += ' 未确认新的队伍预设进展'
            elif run.phase is Phase.LOCK:
                message += ' 未确认阵容上锁'
            elif run.phase is Phase.BUFF:
                message += ' 未确认加成状态'
            raise TimeoutError(message)

    def _handle_result(self, tick, run):
        outcome = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
        if outcome is Outcome.FAILURE:
            if run.phase in (Phase.BATTLE, Phase.STARTING):
                run.defeats += 1
            run.error = f'{self.spec.name}: 检测到失败结算，停止后续挑战'
            if run.phase not in (Phase.FAILED_SETTLEMENT, Phase.CLEANUP):
                run.enter(Phase.FAILED_SETTLEMENT, tick)
        elif outcome is Outcome.SUCCESS:
            if run.phase in (Phase.STARTING, Phase.BATTLE):
                run.enter(Phase.SETTLEMENT, tick)
            # Clear orphan results without claiming a completion.
        elif outcome is Outcome.INTERMEDIATE and run.phase is Phase.STARTING:
            run.enter(Phase.BATTLE, tick)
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
        if getattr(self.settings, 'preset_enabled', False) and not run.preset_applied:
            run.enter(Phase.PRESET, tick)
            return CONTINUE
        run.enter(Phase.LOCK, tick)
        return self._lock(tick, run) if self.spec.on_page(tick) else CONTINUE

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

    def _start(self, tick, run, **selection):
        if click_any(tick, self.spec.group, self.spec.challenges):
            if run.preset_applied and getattr(self.settings, 'preset_enabled', False):
                selection['team_preset'] = self.settings.preset
            run.pending_challenge = selection or None
            run.retried_selection = False
            run.enter(Phase.STARTING, tick)
        return CONTINUE

    def _retry_challenge_selection(self, tick, run, target, **details):
        if run.retried_selection:
            run.error = f'开打前未确认「{target}」'
            run.enter(Phase.CLEANUP, tick)
        else:
            run.retried_selection = True
            run.scripts.pop('setup', None)
            run.enter(Phase.CONFIGURE, tick)
            explain(tick, f'开打前重新确认「{target}」', **details)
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
        if auto_battle_step(tick, run.auto):
            if run.phase is Phase.STARTING:
                run.enter(Phase.BATTLE, tick)
        # Never repeat a challenge click when a tap is lost or a ticket is missing.
        return CONTINUE

    def _settlement(self, tick, run):
        if not self.spec.on_page(tick):
            return CONTINUE
        if run.phase is Phase.SETTLEMENT:
            run.completed += 1
        if run.error or run.completed >= self.settings.times:
            run.enter(Phase.CLEANUP, tick)
            return CONTINUE
        run.scripts.clear()
        run.enter(Phase.CONFIGURE, tick)
        return round_boundary(run, self.spec)

    def _failed_settlement(self, tick, run):
        return self._settlement(tick, run)

    def _cleanup(self, tick, run):
        handler = run.scripts.setdefault(
            'off', make_buff_script(self.settings.buffs, False, self.settings.wait_timeout_ms)
        )
        if handler(tick) is not DONE:
            return CONTINUE
        if not self.spec.on_page(tick) and not (run.cleanup_at_home and tick.match(locator('courtyard', '庭院灯笼_加成'))):
            return CONTINUE
        run.enter(Phase.FINISHED, tick)
        if run.error:
            raise BattleFailed(run.error)
        return DONE
