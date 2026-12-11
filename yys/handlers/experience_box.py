"""Collect the experience flask reward from the player’s own barrier."""
from ..navigation import Scene
from .common import Handler, Status, navigate
from .barrier_card import collect_box


class ExperienceBoxHandler(Handler):
    def start(self, s, run):
        yield from navigate(s, self.navigator, Scene.BARRIER, timeout=self.settings.wait_timeout_ms)
        collected = yield from collect_box(s, self.navigator, '经验酒壶', '酒壶标题', '酒壶领取')
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout=self.settings.wait_timeout_ms)
        return self.finish(Status.COMPLETED if collected else Status.SKIPPED,
                           '已领取经验酒壶' if collected else '酒壶没有可领取经验', collected=collected)
