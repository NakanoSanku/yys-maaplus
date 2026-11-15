"""Offline-only port of 探索贪吃鬼's feeding workflow.

This helper starts/ends on the soul page. It has no registered live task or
automatic inventory-full trigger: the caller must provide verified graph routes
to that page first. Normal exploration still aborts on a full inventory.
"""
from dataclasses import dataclass
from enum import Enum, auto
from maaplus import CONTINUE, DONE
from ..steps.common import now
from ..ui import click, locator


class Stage(Enum):
    OPEN = auto()
    HABITS = auto()
    REALTIME = auto()
    REALTIME_CONFIRM = auto()
    FEED = auto()
    CONFIRM = auto()
    SAVE = auto()
    CLOSE = auto()
    RETURN = auto()
    DONE = auto()


@dataclass(frozen=True)
class Decision:
    stage: Stage
    button: str | None = None


def decide(stage, visible):
    transitions = {
        Stage.OPEN: ('进入奉纳', '贪吃鬼', Stage.HABITS),
        Stage.HABITS: ('进食习惯', '进食习惯', Stage.REALTIME),
        Stage.FEED: ('小屋确定', '立即进食', Stage.CONFIRM),
        Stage.CONFIRM: ('弃置确定', '弃置确定', Stage.SAVE),
        Stage.SAVE: ('小屋确定', '小屋确定', Stage.CLOSE),
        Stage.CLOSE: ('进食习惯', '红叉', Stage.RETURN),
    }
    if stage in transitions:
        required, button, destination = transitions[stage]
        if required in visible and button in visible:
            return Decision(destination, button)
    elif stage in (Stage.REALTIME, Stage.REALTIME_CONFIRM):
        if '实时进食已选中' in visible:
            return Decision(Stage.FEED)
        if stage is Stage.REALTIME and '实时进食未选中' in visible:
            return Decision(Stage.REALTIME_CONFIRM, '实时进食未选中')
    elif stage is Stage.RETURN:
        if '进入奉纳' in visible and not {'进食习惯', '红叉'} & visible:
            return Decision(Stage.DONE)
    return Decision(stage)


class GluttonFeed:
    """Not wired into the live registry; executable with offline fake ticks."""
    keys = ('进入奉纳', '贪吃鬼', '进食习惯', '实时进食已选中', '实时进食未选中',
            '小屋确定', '立即进食', '弃置确定', '红叉')

    def __init__(self, timeout_ms=8000):
        self.stage = Stage.OPEN
        self.since = None
        self.timeout_ms = timeout_ms

    def __call__(self, tick):
        if self.since is None:
            self.since = now(tick)
        if now(tick) - self.since > self.timeout_ms:
            raise TimeoutError(f'Glutton {self.stage.name} timed out')
        visible = {key for key in self.keys if tick.match(locator('清理御魂', key))}
        decision = decide(self.stage, visible)
        if decision.button:
            click(tick, '清理御魂', decision.button)
        if decision.stage is not self.stage:
            self.stage = decision.stage
            self.since = now(tick)
        return DONE if self.stage is Stage.DONE else CONTINUE
