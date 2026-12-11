"""贪吃鬼手动喂食步骤。"""

from dataclasses import dataclass
from enum import Enum, auto

from maaplus import CONTINUE, DONE

from ..steps import now
from ..ui import click, locator


# SoulCleanupHandler verifies every selected item before authorizing manual feeding.
class GluttonStage(Enum):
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
    stage: GluttonStage
    button: str | None = None


def decide(stage, visible):
    transitions = {
        GluttonStage.OPEN: ('进入奉纳', '贪吃鬼', GluttonStage.HABITS),
        GluttonStage.HABITS: ('进食习惯', '进食习惯', GluttonStage.REALTIME),
        GluttonStage.FEED: ('小屋确定', '立即进食', GluttonStage.CONFIRM),
        GluttonStage.CONFIRM: ('弃置确定', '弃置确定', GluttonStage.SAVE),
        GluttonStage.SAVE: ('小屋确定', '小屋确定', GluttonStage.CLOSE),
        GluttonStage.CLOSE: ('进食习惯', '红叉', GluttonStage.RETURN),
    }
    if stage in transitions:
        required, button, destination = transitions[stage]
        if required in visible and button in visible:
            return Decision(destination, button)
    elif stage in (GluttonStage.REALTIME, GluttonStage.REALTIME_CONFIRM):
        if '实时进食已选中' in visible:
            return Decision(GluttonStage.FEED)
        if stage is GluttonStage.REALTIME and '实时进食未选中' in visible:
            return Decision(GluttonStage.REALTIME_CONFIRM, '实时进食未选中')
    elif stage is GluttonStage.RETURN:
        if '进入奉纳' in visible and not {'进食习惯', '红叉'} & visible:
            return Decision(GluttonStage.DONE)
    return Decision(stage)


class GluttonFeed:
    """Drive the original glutton dialog, with optional manual-feed authorization."""
    keys = ('进入奉纳', '贪吃鬼', '进食习惯', '实时进食已选中', '实时进食未选中',
            '小屋确定', '立即进食', '弃置确定', '红叉')

    def __init__(self, timeout_ms=8000, *, authorize=None):
        self.stage = GluttonStage.OPEN
        self.since = None
        self.timeout_ms = timeout_ms
        self.authorize = authorize

    def __call__(self, tick):
        if self.since is None:
            self.since = now(tick)
        if now(tick) - self.since > self.timeout_ms:
            raise TimeoutError(f'Glutton {self.stage.name} timed out')
        visible = {key for key in self.keys if tick.match(locator('清理御魂', key))}
        decision = decide(self.stage, visible)
        if self.authorize is not None:
            if self.stage is GluttonStage.REALTIME and visible & {'实时进食未选中', '实时进食已选中'}:
                decision = Decision(GluttonStage.FEED)
            if self.stage is GluttonStage.CONFIRM:
                decision = (Decision(GluttonStage.SAVE, '进食确定') if tick.match(locator('glutton_confirm', '进食确定'))
                            else Decision(GluttonStage.CONFIRM))
            if decision.button in ('立即进食', '进食确定') and not self.authorize(tick, decision.button):
                return CONTINUE
        if decision.button:
            click(tick, '清理御魂', decision.button)
        if decision.stage is not self.stage:
            self.stage = decision.stage
            self.since = now(tick)
        return DONE if self.stage is GluttonStage.DONE else CONTINUE
