"""Collect the barrier stamina box without touching card placement or purchases."""
from ..navigation import Scene
from .common import Handler, Status, navigate
from .barrier_card import collect_box


class StaminaBoxHandler(Handler):
    def start(self, s, run):
        yield from navigate(s, self.navigator, Scene.BARRIER, timeout=self.settings.wait_timeout_ms)
        collected = yield from collect_box(s, self.navigator, '体力盒', '食盒标题', '体力盒领取')
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout=self.settings.wait_timeout_ms)
        return self.finish(Status.COMPLETED if collected else Status.SKIPPED,
                           '已领取体力食盒' if collected else '当前食盒没有可领取体力', refilled=collected)
