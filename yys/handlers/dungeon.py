"""副本共用的挑战准备、战斗生命周期和结算。"""

from dataclasses import dataclass, field
from enum import auto, Enum
from maaplus import CONTINUE, Tick
from ..decisions import steady_box
from ..navigation import Scene
from ..steps import auto_battle_step, lock_team_step, now, Outcome, prepare_step, share, stable, StableButton, step, switch_buffs
from ..presets import apply
from ..ui import any_hit, click, click_any, locator
from .common import CountedHandler, HandlerRun, navigate, Status


# ── 战斗生命周期 ────────────────────────────────────────────────
# One battle, shared settlement de-duplication and bounded missed-start retries.

class Phase(Enum):
    START = auto()
    STARTING = auto()
    BATTLE = auto()
    RESULT = auto()


PRE_BATTLE = (Phase.START, Phase.STARTING)
BATTLE_MARKERS = ('准备_检测在战斗场景', '自动战斗_战斗界面鬼火8', '副本组队_检测在战斗场景')


class Hook(Enum):
    NONE = auto()
    HANDLED = auto()
    STOP = auto()
    SUBMITTED = auto()


@dataclass(frozen=True)
class ChallengeButton:
    group: str
    key: str
    box: tuple[int, int, int, int] | None

    def steady_from(self, previous):
        return (isinstance(previous, ChallengeButton) and self.group == previous.group
                and self.key == previous.key and bool(self.box and previous.box)
                and steady_box((previous.box,), (self.box,)) is not None)


@dataclass
class BattleResult:
    outcome: Outcome = Outcome.NONE
    reason: str = ''
    attempts: int = 0
    entered: bool = False
    next_challenge: tuple[Tick, ChallengeButton] | None = None
    phase: Phase = Phase.START
    entry_timed_out: bool = False
    recovered_to_home: bool = False
    selection: dict[str, str | int | bool] = field(default_factory=dict)


def fight(s, settings, *, page, start, success, max_misses=6,
          hook=None, intermediate=('胜利结算',), member=False, confirm_return=False,
          confirmed_start=None, defeat_marker=None, check_start=None,
          progress=None, entry_timeout_ms=0, preparation_markers=(), submit=None):
    phase = Phase.START
    result = progress if progress is not None else BattleResult()
    track_entry = progress is not None or entry_timeout_ms > 0
    started = now(s.tick)
    last_click = None
    prepare = StableButton()
    automatic = StableButton()
    victory_seen = False
    previous_return = None

    def enter(next_phase, *, reset_clock=False):
        nonlocal phase, started
        phase = result.phase = next_phase
        s.tick.state['battle_phase'] = phase.name
        if reset_clock:
            started = now(s.tick)

    def entry_timeout():
        result.entry_timed_out = True
        result.reason = f'点击挑战后 {entry_timeout_ms / 1000:g} 秒内未确认入战'
        return result

    while True:
        s.tick.state['battle_phase'] = phase.name
        if s.tick.state.pop('recovered_to_home', False):
            result.recovered_to_home = True
            result.reason = '战斗期间断线重启返回庭院，本场结果未知'
            return result
        paused_at = s.tick.state.pop('network_resumed_from', None)
        if paused_at is not None:
            started += max(0, now(s.tick) - max(started, paused_at))
            previous_return = None
            confirmed_start = None
        waiting = phase is Phase.STARTING and entry_timeout_ms > 0
        limit = (entry_timeout_ms if waiting else
                 settings.wait_timeout_ms if phase is Phase.RESULT else settings.battle_timeout_ms)
        if member and phase is Phase.START:
            limit = settings.teammate_wait_seconds * 1000
        expired = now(s.tick) - started > limit
        if expired and not waiting:
            raise TimeoutError(f'Battle {phase.name} timed out')
        # Settlement is phase-local: no extra world recognition on idle ticks.
        outcome = step(s.tick, success=success, intermediate=intermediate, defeat_marker=defeat_marker)
        if outcome is Outcome.INTERMEDIATE and phase is not Phase.RESULT:
            victory_seen = True
            if phase is Phase.STARTING or (phase is Phase.START and (last_click is not None or member)):
                result.entered = True
                enter(Phase.BATTLE, reset_clock=waiting)
        if outcome is not Outcome.NONE:
            previous_return = None
            if outcome in (Outcome.SUCCESS, Outcome.FAILURE) and phase is not Phase.RESULT:
                result.entered = True
                result.outcome = outcome
                enter(Phase.RESULT, reset_clock=True)
            elif outcome is Outcome.BLOCKED and expired:
                return entry_timeout()
            yield CONTINUE
            continue
        if waiting:
            received = (any_hit(s.tick, '准备', ('准备', '准备一')) or any_hit(s.tick, 'battle', BATTLE_MARKERS)
                        or any(s.tick.match(marker) for marker in preparation_markers))
            if received:
                result.entered = True
                enter(Phase.BATTLE, reset_clock=True)
            elif expired:
                return entry_timeout()
        if hook and result.outcome is not Outcome.FAILURE:
            action = yield from hook(s, phase)
            if action is Hook.SUBMITTED:
                if track_entry:
                    if entry_timeout_ms:
                        last_click = now(s.tick)
                    enter(Phase.STARTING, reset_clock=bool(entry_timeout_ms))
                yield CONTINUE
                continue
            if action is Hook.HANDLED:
                previous_return = None
                continue
            if action is Hook.STOP:
                result.reason = 'gameplay stop condition'
                return result
        on_page = page(s.tick)
        if phase is Phase.RESULT:
            # A return frame can flash before the same settlement reappears.
            if on_page and (not confirm_return or result.outcome is not Outcome.SUCCESS or previous_return):
                if isinstance(on_page, ChallengeButton) and on_page.steady_from(previous_return):
                    result.next_challenge = (s.tick, on_page)
                s.tick.state.pop('battle_ended_offline', None)
                return result
            previous_return = on_page
            yield CONTINUE
            continue
        if on_page and s.tick.state.pop('battle_ended_offline', False) and (result.entered or last_click is not None):
            if not victory_seen:
                result.entered = True
                result.reason = '断线期间战斗已结束，返回挑战页后未见结算'
                return result
        if phase in PRE_BATTLE and on_page and check_start is not None:
            reason = check_start(s.tick)
            if reason:
                result.reason = reason
                return result
        if prepare_step(s.tick, prepare, settings.prepare_stable_ms) or auto_battle_step(s.tick, automatic):
            result.entered = True
            enter(Phase.BATTLE)
            yield CONTINUE
            continue
        if not on_page:
            if any_hit(s.tick, 'battle', BATTLE_MARKERS):
                result.entered = True
                enter(Phase.BATTLE)
            yield CONTINUE
            continue
        if phase is Phase.BATTLE:
            if victory_seen:
                # Live 2026-11-13 秘闻 first clear: 胜利 screen, then straight back to the
                # challenge page with no 竞速结算/达摩奖励. The win was observed, so count it.
                result.entered = True
                result.outcome = Outcome.SUCCESS
                if not confirm_return:
                    return result
                enter(Phase.RESULT, reset_clock=True)
                previous_return = on_page
                yield CONTINUE
                continue
            raise RuntimeError('Battle returned without a recognized settlement')
        if member:
            yield CONTINUE
            continue
        if last_click is not None and (entry_timeout_ms or now(s.tick) - last_click < 3000):
            yield CONTINUE
            continue
        if result.attempts >= max_misses:
            result.reason = 'challenge unchanged after bounded retries'
            return result
        if confirmed_start is not None and confirmed_start[0] is s.tick and confirmed_start[1] == on_page:
            clicked = (submit or click_any)(s.tick, on_page.group, (on_page.key,))
        else:
            clicked = yield from start(s)
        confirmed_start = None
        if clicked:
            result.attempts += 1
            last_click = now(s.tick)
            if track_entry and phase is Phase.START:
                enter(Phase.STARTING, reset_clock=bool(entry_timeout_ms))
        yield CONTINUE


# ── 挑战准备 ────────────────────────────────────────────────────

def lock(s, group, unlocked, locked, timeout, *, allow_missing=False):
    started = now(s.tick)
    while True:
        if allow_missing and not any_hit(s.tick, group, unlocked + locked):
            return
        if not lock_team_step(s.tick, group, unlocked, locked):
            return
        if now(s.tick) - started > timeout:
            raise TimeoutError(f'{group}: could not confirm locked formation')
        yield CONTINUE


def challenge_button(tick, group, keys):
    for key in keys:
        hit = tick.match(locator(group, key))
        if hit:
            return ChallengeButton(group, key, tuple(hit.box) if hit.box else None)
    return None


def challenge(s, group, keys, *, verify=None, submit=None):
    button = challenge_button(s.tick, group, keys)
    if button is None:
        return False
    target = yield from stable(s, locator(group, button.key), 3000)
    if target:
        if verify is not None:
            verify(s.tick)
        return (submit or click_any)(s.tick, group, keys)
    return False


class HeroHook:
    """Shared challenge confirmation for the two hero dungeons."""

    def __init__(self, group, settings):
        self.group = group
        self.settings = settings
        self.stop_reason = ''
        self.start_confirmed = False

    def run(self, s, phase):
        if phase is Phase.BATTLE and any_hit(s.tick, 'battle',
                ('准备_检测在战斗场景', '副本组队_检测在战斗场景')):
            return Hook.NONE
        action = yield from self.dialog(s, phase)
        if action is not Hook.NONE:
            return action
        if phase in PRE_BATTLE and any_hit(s.tick, self.group, ('开始挑战',)):
            if not (self.settings.start_wait_seconds and self.start_confirmed):
                if click(s.tick, self.group, '开始挑战'):
                    self.start_confirmed = True
                    return Hook.SUBMITTED
            yield CONTINUE
            return Hook.HANDLED
        return Hook.NONE


@dataclass
class BattleRun(HandlerRun):
    completed: int = 0
    attacks: int = 0
    active_battle: BattleResult | None = None
    last_confirmed_challenge: dict[str, str | int | bool] | None = None

    @property
    def confirmed_challenge(self):
        if self.active_battle is not None and self.active_battle.entered:
            return self.active_battle.selection or None
        return self.last_confirmed_challenge

    @property
    def battle_phase(self):
        battle = self.active_battle
        if battle is None:
            return 'START'
        if battle.phase is Phase.RESULT:
            return 'FAILED_SETTLEMENT' if battle.outcome is Outcome.FAILURE else 'SETTLEMENT'
        return battle.phase.name

    def record_battle(self, result):
        if result.entered:
            self.attacks += 1
            self.last_confirmed_challenge = result.selection or None
        self.active_battle = None


@dataclass
class DungeonRun(BattleRun):
    clicks: int = 0
    reason: str = ''
    failed: bool = False
    next_challenge: tuple[Tick, ChallengeButton] | None = None
    applied_preset: str | None = None


class DungeonHandler(CountedHandler):
    run_type = DungeonRun
    allow_missing_lock = False
    max_misses = 6
    share_key = None
    preset_entry = None
    preparation_markers = ()

    def __init__(self, settings, navigator, spec):
        super().__init__(settings, navigator)
        self.spec = spec

    @property
    def current_phase(self):
        run = self.last_run
        if run is None or run.phase is None:
            return None
        if run.phase == self.cleanup:
            return 'CLEANUP'
        if run.phase != self.battle:
            return 'CONFIGURE'
        return run.battle_phase

    def start(self, s, run):
        spec = self.spec
        config = self.settings
        if config.preset_enabled and (yield from apply(s, config.preset, entry=self.preset_entry)):
            run.applied_preset = config.preset
        if config.lock_team:
            yield from lock(s, spec.group, spec.unlocked, spec.locked, config.wait_timeout_ms,
                            allow_missing=self.allow_missing_lock)
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        return self.battle

    def challenge_page(self, tick):
        spec = self.spec
        return challenge_button(tick, spec.group, spec.challenges) or any_hit(tick, spec.group, spec.locked)

    def engage(self, s):
        return challenge(s, self.spec.group, self.spec.challenges, submit=self.submit_challenge)

    def observe_challenge(self, tick):
        preset = self.last_run.applied_preset
        return {'team_preset': preset} if preset else {}

    def submit_challenge(self, tick, group, keys):
        selection = self.observe_challenge(tick)
        if not click_any(tick, group, keys):
            return False
        self.last_run.active_battle.selection = selection
        return True

    def battle(self, s, run):
        spec, config = self.spec, self.settings
        if run.completed >= config.times:
            return self.cleanup
        s.tick.state['battle_attacks'] = run.attacks
        hook = self.make_hook()
        confirmed_start, run.next_challenge = run.next_challenge, None
        run.active_battle = BattleResult()
        result = yield from fight(
            s, config, page=self.challenge_page, start=self.engage,
            success=spec.success, hook=hook.run,
            max_misses=self.max_misses, confirm_return=True, confirmed_start=confirmed_start,
            progress=run.active_battle, entry_timeout_ms=config.start_wait_seconds * 1000,
            preparation_markers=self.preparation_markers, submit=self.submit_challenge)
        run.record_battle(result)
        run.clicks += result.attempts
        if result.outcome is not Outcome.SUCCESS:
            run.failed = result.outcome is Outcome.FAILURE or not hook.stop_reason
            run.reason = hook.stop_reason or result.reason or f'{spec.name}出现失败结算'
            if result.entry_timed_out:
                # The game may still be opening the battle. Preserve this screen for review.
                return self.finish_run(run)
            return self.cleanup
        run.completed += 1
        if hook.stop_reason:
            run.reason = hook.stop_reason
            return self.cleanup
        if run.completed < config.times:
            run.next_challenge = result.next_challenge
        return self.battle

    def cleanup(self, s, run):
        spec, config = self.spec, self.settings
        yield from switch_buffs(s, config.buffs, False, config.wait_timeout_ms)
        if self.share_key and config.share_reward and run.completed and not run.failed:
            yield from share(s, spec.group, self.share_key, config.wait_timeout_ms)
        yield from navigate(s, self.navigator, Scene.EXPLORE, config.wait_timeout_ms)
        return self.finish_run(run)

    def finish_run(self, run):
        status = Status.FAILED if run.failed else (Status.COMPLETED if run.completed else Status.SKIPPED)
        return self.finish(status, run.reason,
                           completed=run.completed, attacks=run.attacks, challenge_clicks=run.clicks,
                           target=self.settings.times)
