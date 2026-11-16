from dataclasses import dataclass, field, asdict
from enum import Enum
from maaplus import CONTINUE, DONE, NavigationState, script
from ..steps.common import now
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
class FlowResult:
    status: Status
    reason: str = ''
    details: dict = field(default_factory=dict)

    def json(self):
        return asdict(self)


STATUS_TEXT = {
    Status.COMPLETED: '完成', Status.SKIPPED: '跳过',
    Status.NOT_PORTED: '尚未移植', Status.FAILED: '失败', Status.INTERRUPTED: '被打断',
}


class Flow:
    def __init__(self, settings, navigator):
        self.settings = settings
        self.navigator = navigator
        self.result = None
        self._told_result = None
        if hasattr(self, 'run'):
            self._script = script(self.run)

    def __call__(self, tick):
        outcome = self._script(tick)
        if self.result is not None and self.result is not self._told_result:
            self._told_result = self.result
            reason = f'：{self.result.reason}' if self.result.reason else ''
            explain(tick, f'流程结果：{STATUS_TEXT.get(self.result.status, self.result.status)}{reason}')
        return outcome

    def explain(self, s, message, **fields):
        """One line of this flow's logic for the person checking the run (see yys/logic.py)."""
        explain(s.tick, message, **fields)

    @property
    def completed(self):
        return int(self.result is not None and self.result.status is Status.COMPLETED)

    def finish(self, status=Status.COMPLETED, reason='', **details):
        self.result = FlowResult(status, reason, details)
        return DONE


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


class UnsupportedFlow(Flow):
    def __init__(self, settings, navigator, reason):
        super().__init__(settings, navigator)
        self.reason = reason

    def __call__(self, tick):
        return self.finish(Status.NOT_PORTED, self.reason)
