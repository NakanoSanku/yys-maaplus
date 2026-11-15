from dataclasses import dataclass, field, asdict
from enum import Enum
from maaplus import CONTINUE, DONE, NavigationState, script
from ..steps.common import now
from ..ui import click, locator


class Status(str, Enum):
    COMPLETED = 'completed'
    SKIPPED = 'skipped'
    READ_ONLY = 'read_only'
    NOT_PORTED = 'not ported'
    FAILED = 'failed'
    INTERRUPTED = 'interrupted'


@dataclass
class FlowResult:
    status: Status
    reason: str = ''
    details: dict = field(default_factory=dict)

    def json(self):
        return asdict(self)


class Flow:
    def __init__(self, settings, navigator):
        self.settings = settings
        self.navigator = navigator
        self.result = None
        if hasattr(self, 'run'):
            self._script = script(self.run)

    def __call__(self, tick):
        return self._script(tick)

    @property
    def completed(self):
        return int(self.result is not None and self.result.status is Status.COMPLETED)

    def finish(self, status=Status.COMPLETED, reason='', **details):
        self.result = FlowResult(status, reason, details)
        return DONE


def navigate(s, navigator, target, timeout=30_000):
    started = now(s.tick)
    while navigator.ensure(target, s.tick) is not NavigationState.READY:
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


class UnsupportedFlow(Flow):
    def __init__(self, settings, navigator, reason):
        super().__init__(settings, navigator)
        self.reason = reason

    def __call__(self, tick):
        return self.finish(Status.NOT_PORTED, self.reason)
