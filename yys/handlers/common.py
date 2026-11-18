from collections.abc import Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from maaplus import CONTINUE, DONE, NavigationState, script
from ..steps import now
from ..ui import click, locator
from ..logic import explain


def center(box):
    x, y, width, height = box
    return x + width / 2, y + height / 2


class Status(str, Enum):
    COMPLETED = 'completed'
    SKIPPED = 'skipped'
    NOT_PORTED = 'not ported'
    FAILED = 'failed'
    INTERRUPTED = 'interrupted'


@dataclass
class HandlerResult:
    status: Status
    reason: str = ''
    details: dict = field(default_factory=dict)

    def json(self):
        return asdict(self)


STATUS_TEXT = {
    Status.COMPLETED: '完成', Status.SKIPPED: '跳过',
    Status.NOT_PORTED: '尚未移植', Status.FAILED: '失败', Status.INTERRUPTED: '被打断',
}


@dataclass
class HandlerRun:
    phase: Callable | None = field(default=None, init=False, repr=False)
    active_step: Callable | None = field(default=None, init=False, repr=False)
    result: HandlerResult | None = field(default=None, init=False)


class Handler:
    """Run one phase at a time, with progress owned by the current task execution.

    A phase may wait using MaaPlus script steps and returns the next phase or a result.
    """

    run_type = HandlerRun

    def __init__(self, settings, navigator):
        self.settings = settings
        self.navigator = navigator
        self.result = None
        self._run_key = object()

    def __call__(self, tick):
        run = tick.state.get(self._run_key)
        if run is None:
            run = self.run_type()
            run.phase = self.start
            tick.state[self._run_key] = run
        self.result = run.result
        # A finished step can enter the next phase on the same observation.
        while run.phase is not None:
            if run.active_step is None:
                run.active_step = self._phase_step(run)
            outcome = run.active_step(tick)
            if outcome is not DONE:
                return outcome
            run.active_step = None
        self.result = run.result
        reason = f'：{self.result.reason}' if self.result.reason else ''
        explain(tick, f'流程结果：{STATUS_TEXT[self.result.status]}{reason}')
        return DONE

    @staticmethod
    def _phase_step(run):
        @script
        def execute(s):
            transition = yield from run.phase(s, run)
            if isinstance(transition, HandlerResult):
                run.result = transition
                run.phase = None
            elif callable(transition):
                run.phase = transition
            else:
                raise TypeError(f'{run.phase.__name__} must return a phase or a task result')

        return execute

    def explain(self, s, message, **fields):
        explain(s.tick, message, **fields)

    @property
    def completed(self):
        return int(self.result is not None and self.result.status is Status.COMPLETED)

    @staticmethod
    def finish(status=Status.COMPLETED, reason='', **details):
        return HandlerResult(status, reason, details)


class CountedHandler(Handler):
    @property
    def completed(self):
        return self.result.details.get('completed', 0) if self.result else 0


REWARD_OVERLAY = ('领取邮箱', '获得奖励')


def clear_rewards(s, grace=2_000):
    """Dismiss reward popups, including one that appears late; returns after `grace` ms without one."""
    started = now(s.tick)
    while now(s.tick) - started <= grace:
        if click(s.tick, *REWARD_OVERLAY):
            started = now(s.tick)
        yield CONTINUE


def navigate(s, navigator, target, timeout=30_000):
    started = now(s.tick)
    while True:
        # A reward popup left over a page hides the entries the navigator needs (live 2026-11-15:
        # the mail reward stayed over the courtyard and the next task timed out).
        if click(s.tick, *REWARD_OVERLAY):
            yield CONTINUE
            continue
        if navigator.ensure(target, s.tick) is NavigationState.READY:
            return
        if now(s.tick) - started > timeout:
            raise TimeoutError(f'Navigation to {target.name} timed out')
        yield CONTINUE


def press(s, group, key, timeout=30_000):
    yield from s.wait(locator(group, key), timeout=timeout)
    click(s.tick, group, key)
    yield CONTINUE


def settle(s, group, keys, page, timeout=30_000):
    started = now(s.tick)
    while True:
        handled = False
        for key in keys:
            if click(s.tick, group, key):
                handled = True
                break
        if handled:
            yield CONTINUE
            continue
        if page(s.tick):
            return
        if now(s.tick) - started > timeout:
            raise TimeoutError('Reward did not return to a recognized page')
        yield CONTINUE
