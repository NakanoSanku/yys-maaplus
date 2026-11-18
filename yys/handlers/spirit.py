"""选择御灵难度并确认阵容控制条可操作。"""
from ..logic import explain
from ..navigation import Scene
from ..steps import wait_for
from ..ui import any_hit, locator
from .battle import BattleHandler, click_config
from .common import navigate


def formation_controls(tick):
    return any_hit(tick, '御灵', ('御灵阵容上锁', '御灵阵容解锁'))


class SpiritHandler(BattleHandler):
    def __init__(self, spec, settings, navigator):
        super().__init__(spec, settings)
        self.navigator = navigator

    def configure_challenge(self, session):
        settings = self.settings
        if settings.lock_team and not (yield from wait_for(session, formation_controls, 3000)):
            explain(session.tick, '御灵阵容控制条缺失，重新进入挑战页')
            yield from navigate(session, self.navigator, Scene.EXPLORE, settings.wait_timeout_ms)
            yield from navigate(session, self.navigator, Scene.SPIRIT, settings.wait_timeout_ms)
            if not (yield from wait_for(session, formation_controls, 3500)):
                raise RuntimeError('重新进入御灵后仍找不到阵容控制条')
            session.tick.state.pop('preset_application', None)
            session.tick.state['battle'].preset_applied = False
        level = ('一', '二', '三')[settings.difficulty - 1]
        selected = locator('御灵', '御灵' + level + '层_已选择')
        if session.tick.match(selected):
            return
        # Source clicked twice without validating. Require its existing selected-color evidence.
        for _ in range(2):
            yield from click_config(session, '御灵', '选择御灵' + level + '层', settings.wait_timeout_ms)
        yield from session.wait(selected)
