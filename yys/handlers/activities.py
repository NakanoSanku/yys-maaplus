"""Common activity lifecycle, scene checks and input timing."""
from dataclasses import dataclass, field

from maaplus import CONTINUE, DONE

from ..steps import InputGate, Marking, Outcome, Withdrawal, now, prepare, resumed, settlement, withdraw_stable
from ..presets import INVESTIGATION_PRESET_ENTRY, optional_step
from ..ui import locator
from ..ui.titles import title_marker


PRESET_ENTRIES = {
    '探查': INVESTIGATION_PRESET_ENTRY,
    '斗技': ('duel_match', '阵容预设'),
    '活动': ('monthly_challenge_1', '活动预设'),
    '活动二': ('monthly_challenge_1', '活动预设'),
}


@dataclass(frozen=True)
class Spec:
    group: str
    challenge: tuple
    success: tuple
    locked: tuple = ()
    unlocked: tuple = ()
    attempts: int = 5
    label: str = ''
    failure: tuple = ('失败结算通用',)
    prepare_key: str = ''
    deploy_key: str = ''
    force_auto: bool = False


@dataclass
class Run:
    phase: str = 'PAGE'
    since: float | None = None
    completed: int = 0
    attacks: int = 0
    challenge_attempts: int = 0
    active: bool = False
    entered: bool = False
    victory_seen: bool = False
    failed: bool = False
    terminal_loss: bool = False
    result_seen: bool = False
    result_absent: int = 0
    preset_applied: bool = False
    locked: bool = False
    marked: bool = False
    marker: object = None
    reminder_ticked: bool = False
    waiting_summon: bool = False
    summon_intent: bool = False
    timed_exit: bool = False
    withdrawal: Withdrawal = Withdrawal.RETURN
    battle_at: float | None = None
    reason: str = ''
    gate: InputGate = field(default_factory=InputGate)

    def phase_to(self, name, now):
        if self.phase != name:
            self.phase, self.since = name, now

    def next_battle(self, now):
        self.active = self.entered = self.victory_seen = self.failed = self.result_seen = False
        self.result_absent = self.challenge_attempts = 0
        self.marked = self.timed_exit = False
        self.marker = None
        self.withdrawal = Withdrawal.RETURN
        self.battle_at = None
        self.gate.reset()
        self.phase_to('PAGE', now)


class Screens:
    continue_on_failure = False

    def __init__(self, tick, run, settings, spec, title):
        self.tick, self.r, self.settings = tick, run, settings
        self.spec, self.title = spec, title

    def hit(self, key):
        return self.tick.match(locator(self.spec.group, key))

    def press(self, key, **kwargs):
        return self.r.gate.click(self.tick, self.spec.group, key, **kwargs)

    def label(self):
        # The generic challenge/lock/X artwork is insufficient. Pair with a page title.
        return self.tick.match(self.title)

    def page(self):
        # OCR only on a candidate challenge page, never on every battle tick.
        return any(self.hit(k) for k in self.spec.challenge) and self.label()

    def phase(self, name):
        self.r.phase_to(name, now(self.tick))

    def stop(self, reason):
        self.r.reason = reason
        self.phase('LEAVE')

    def stop_at_win_count(self):
        return self.r.completed >= self.settings.times

    def overlays(self):
        return False

    def results(self):
        r = self.r
        if not r.active:
            return False  # orphan rewards cannot become a newly completed battle
        if self.observe_settlement():
            return True
        planned_exit = r.timed_exit and r.withdrawal is Withdrawal.RESULT
        if not (r.result_seen or r.victory_seen or planned_exit):
            return False
        returned, counted = self.result_return()
        if not returned:
            return False
        self.tick.state.pop('battle_ended_offline', None)
        r.completed += int(counted)
        r.terminal_loss = r.failed and not self.continue_on_failure and not planned_exit
        r.next_battle(now(self.tick))
        r.waiting_summon = r.summon_intent = False
        if r.terminal_loss:
            self.stop('battle failed')
        elif self.stop_at_win_count():
            self.stop('requested count reached')
        return True

    def observe_settlement(self):
        r = self.r
        outcome = settlement(self.tick, r.gate, success=self.spec.success,
                             failure=self.spec.failure, intermediate=('通用胜利结算',))
        if outcome is Outcome.BLOCKED:
            return True
        if outcome is not Outcome.NONE:
            # Fast fights can reach settlement without a battle screenshot.
            if not r.entered:
                r.attacks += 1
                r.entered = True
            r.failed |= outcome is Outcome.FAILURE
            r.victory_seen |= outcome in (Outcome.INTERMEDIATE, Outcome.SUCCESS)
            r.result_seen |= outcome in (Outcome.SUCCESS, Outcome.FAILURE)
            self.phase('RESULT')
            return True
        return False

    def result_return(self):
        return self.page(), self.count_result()

    def count_result(self):
        return ((self.r.timed_exit and self.r.withdrawal is Withdrawal.RESULT)
                or (not self.r.failed and (self.r.victory_seen or self.r.result_seen)))

    def battle(self):
        r = self.r
        if not r.active:
            return False
        if r.timed_exit and r.withdrawal is not Withdrawal.RESULT:
            r.withdrawal = withdraw_stable(self.tick, r.withdrawal, r.gate)
            return True
        if self.spec.prepare_key and self.hit(self.spec.prepare_key):
            self.press(self.spec.prepare_key)
            self.phase('BATTLE')
            return True
        if prepare(self.tick, r.gate):
            self.phase('BATTLE')
            return True
        if self.spec.deploy_key and self.hit(self.spec.deploy_key):
            self.phase('BATTLE')
            self.press(self.spec.deploy_key)
            return True
        if not self.tick.match(locator('battle', '准备_检测在战斗场景')):
            return False
        if not r.entered:
            r.entered = True
            r.attacks += 1
        self.phase('BATTLE')
        if r.battle_at is None:
            r.battle_at = now(self.tick)
        if getattr(self.settings, 'timed_exit', False) and now(self.tick) - r.battle_at >= self.settings.timed_exit_ms:
            r.timed_exit = True
            return True
        if self.spec.force_auto and self.tick.match(locator('battle', '自动战斗_战斗界面鬼火8')):
            r.gate.click(self.tick, 'battle', '自动战斗_战斗界面鬼火8')
            return True
        if self.settings.mark and not r.marked:
            self.mark_target()
        return True

    def mark_target(self):
        if self.r.marker is None:
            self.r.marker = Marking(True, self.settings.mark_position)
        if self.r.marker.step(self.tick):
            self.r.marked = True

    def entry(self):
        return False

    def lobby(self):
        return False

    def preset(self):
        entry = PRESET_ENTRIES[self.spec.group]
        if optional_step(self.tick, self.settings, entry=entry) and self.page():
            self.r.preset_applied = True
            self.phase('PAGE')

    def before_challenge(self):
        return True

    def challenge(self):
        r = self.r
        if not self.page():
            return False
        if r.phase == 'RESULT':
            return True  # result-return policy owns this transition
        ended_offline = self.tick.state.pop('battle_ended_offline', False)
        if r.active and ended_offline:
            r.terminal_loss = True
            self.stop('断线期间战斗已结束，返回挑战页后未见结算')
            return True
        if self.stop_at_win_count():
            self.stop('requested count reached')
            return True
        if not self.before_challenge():
            return True
        if self.settings.preset_enabled and not r.preset_applied:
            if self.tick.match(locator(*PRESET_ENTRIES[self.spec.group])):
                self.phase('PRESET')
                self.preset()
            return True
        if self.spec.locked and getattr(self.settings, 'lock_team', True) and not r.locked:
            if any(self.hit(k) for k in self.spec.locked):
                r.locked = True
            else:
                for key in self.spec.unlocked:
                    if self.hit(key):
                        self.press(key)
                        break
                return True
        for key in self.spec.challenge:
            if self.hit(key):
                if r.challenge_attempts >= self.spec.attempts:
                    self.stop('challenge did not enter after bounded retries')
                    return True
                if self.press(key, limit=self.spec.attempts):
                    r.challenge_attempts += 1
                    r.active = True
                    self.phase('ENTER')
                return True
        return False

    def leave(self):
        return True

    def advance(self):
        if self.r.phase == 'PRESET':
            self.preset()
            return CONTINUE
        for step in (self.results, self.battle, self.entry, self.lobby, self.challenge):
            if step():
                break
        return CONTINUE


class EventScreens(Screens):
    def overlays(self):
        if self.hit('御魂满'):
            raise RuntimeError('御魂满：停止，不清理御魂')
        if self.hit('限购界面'):
            self.stop('tickets exhausted / purchase page; no purchase')
            return True
        return False


class ManualHandler:
    run_type = Run
    screens_type = Screens
    require_title = False

    def __init__(self, spec, settings):
        self.spec, self.settings, self.last_run = spec, settings, None
        label = settings.page_title.strip() or self.policy.label
        # Literal OCR page label; no regex supplied by config and no generic glyph marker.
        self.title = title_marker(spec.key, label)

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def make_screens(self, tick, run):
        return self.screens_type(tick, run, self.settings, self.policy, self.title)

    def phase_timeout(self, run):
        return self.settings.battle_timeout_ms if run.phase in ('BATTLE', 'THROW') else self.settings.wait_timeout_ms

    def __call__(self, tick):
        if not getattr(self.settings, 'enabled', True):
            raise ValueError(f'{self.spec.key}: disabled event; set enabled=true explicitly')
        if self.require_title and not self.settings.page_title.strip():
            raise ValueError(f'{self.spec.key}.page_title is required: the legacy event has no unique page marker')
        r = tick.state.get(self.spec.key)
        if r is None:
            r = tick.state[self.spec.key] = self.run_type()
        self.last_run = r
        if r.since is None:
            r.since = now(tick)
        resumed(r, tick)
        if tick.state.pop('recovered_to_home', False):
            tick.state.pop('preset_application', None)
            tick.state.pop('battle_ended_offline', None)
            if r.phase != 'LEAVE':
                r.next_battle(now(tick))
                r.since = now(tick)
                r.locked = r.preset_applied = r.reminder_ticked = False
                r.summon_intent = r.waiting_summon = False
        timeout = self.phase_timeout(r)
        since = r.since
        if r.phase == 'PRESET':
            since = max(since, tick.state.get('preset_application', {}).get('last_confirmed_at', since))
        if timeout is not None and now(tick) - since > timeout:
            raise TimeoutError(f'{self.spec.name}: {r.phase} did not advance')
        screen = self.make_screens(tick, r)
        if r.phase == 'LEAVE':
            if not screen.leave():
                return CONTINUE
            if r.terminal_loss:
                raise RuntimeError(r.reason)
            return DONE
        if r.phase == 'RESULT' and screen.results():
            if r.phase == 'PAGE':
                screen.overlays()
            return CONTINUE
        if screen.overlays() or r.phase == 'RESULT':
            return CONTINUE
        return screen.advance()
