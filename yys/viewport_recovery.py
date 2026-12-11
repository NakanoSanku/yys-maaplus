"""Bounded recovery from a black 3D world with responsive game controls."""

from maaplus import CONTINUE, DONE, GuardResult, script

from .game_login import LoginVerificationRequired
from .game_maintenance import MaintenanceDetected
from .logic import explain, profile_anomaly
from .navigation import Scene
from .steps import close_active_buffs, stable_reading, wait_for
from .ui import click, locator
from .viewport import VIEWPORT_BLACK, VIEWPORT_RECOVERED, ViewportRecoveryRequired, dark_viewport


_VIEWPORTS = (Scene.COURTYARD, Scene.TOWN, Scene.BARRIER)


class ViewportRecovery:
    def __init__(self, settings, navigator, *, restart, squad_bound):
        self.settings = settings
        self.navigator = navigator
        self.restart = restart
        self.squad_bound = squad_bound

    def _has_roster_entry(self, tick):
        return tick.match(locator('courtyard', '式神录入口')) or tick.match(locator('courtyard', '式神录文字'))

    def _scene(self, tick):
        previous = tick.state.get('last_observed_scene')
        scene = self.navigator.detect(tick)
        if scene in (Scene.COURTYARD, Scene.TOWN):
            if tick.match(locator('courtyard', '庭院灯笼_加成')) and self._has_roster_entry(tick):
                # The shared dock survives when the 3D町中 sign disappears.
                return Scene.TOWN if previous is Scene.TOWN else scene
        elif scene in (None, Scene.BARRIER) and tick.match(locator('寄养', '一键返回')):
            if tick.match(locator('barrier', '经验酒壶')) and tick.match(locator('barrier', '体力盒')):
                return Scene.BARRIER
        return None

    def __call__(self, tick):
        operation = tick.state.get('viewport_recovery')
        if operation is None:
            if not dark_viewport(tick.image) or (scene := self._scene(tick)) is None:
                tick.state.pop('viewport_black_sample', None)
                return GuardResult.IGNORE
            previous = tick.state.get('viewport_black_sample')
            tick.state['viewport_black_sample'] = scene
            if previous is not scene:
                return GuardResult.HANDLED
            tick.state.pop('viewport_black_sample', None)
            profile_anomaly(tick, VIEWPORT_BLACK, scene.name)
            explain(tick, '检测到 3D 视口全黑，正在尝试恢复')
            def restore(session):
                yield from self._recover(session, scene)
            operation = tick.state['viewport_recovery'] = script(restore)
        try:
            result = operation(tick)
        except (ViewportRecoveryRequired, LoginVerificationRequired, MaintenanceDetected):
            raise
        except (OSError, RuntimeError, TimeoutError) as exc:
            raise ViewportRecoveryRequired('3D 视口恢复失败，请检查游戏画面') from exc
        if result is not DONE:
            return GuardResult.HANDLED
        tick.state.pop('viewport_recovery', None)
        return GuardResult.INVALIDATE

    def _visible_3d(self, tick):
        return not dark_viewport(tick.image) and self.navigator.detect(tick) in _VIEWPORTS

    def _soft_recover(self, session):
        frame = session.tick
        current = self._scene(frame)
        if current is None:
            return False
        if current is Scene.BARRIER:
            entered = click(frame, '寄养', '一键返回')
            interim = Scene.GUILD
        else:
            roster = self._has_roster_entry(frame)
            entered = roster and roster.click()
            interim = Scene.ROSTER
        if not entered:
            return False
        yield CONTINUE
        if not (yield from wait_for(session, lambda tick: self.navigator.detect(tick) is interim, 3500)):
            return False
        yield from session.sleep(1500)
        if self.navigator.detect(session.tick) is not interim:
            return False
        if interim is Scene.GUILD:
            returned = click(session.tick, '寄养', '进入结界') or click(session.tick, '寄养', '进入结界2')
        else:
            returned = click(session.tick, 'preset', '式神录返回')
        if not returned:
            return False
        yield CONTINUE
        return bool((yield from stable_reading(session, lambda tick: self._visible_3d(tick) or None, 3500)))

    def _recover(self, session, scene):
        for _ in range(2):
            if self._visible_3d(session.tick) or (yield from self._soft_recover(session)):
                profile_anomaly(session.tick, VIEWPORT_RECOVERED, scene.name)
                explain(session.tick, '已确认 3D 场景重新绘制')
                return
        policy = self.settings.guards
        if (not policy.restart_on_disconnect or not policy.auto_login or self.squad_bound()
                or session.tick.context.task_name == '切换账号' or session.state.get('viewport_restarted')):
            raise ViewportRecoveryRequired('3D 视口仍为黑屏，请在模拟器恢复后继续')
        session.state['viewport_restarted'] = True
        session.state.setdefault('recovery', {})
        session.state.pop('recovered_to_home', None)
        close_active_buffs(session.tick.runtime, timeout=1500)
        restore = self.restart(self.settings)
        while restore(session.tick) is not DONE:
            yield CONTINUE
        if not (session.state.get('recovered_to_home') and self._visible_3d(session.tick)):
            raise ViewportRecoveryRequired('重启后未确认可用的庭院画面，请在模拟器检查')
        session.state['recovery'].clear()
        profile_anomaly(session.tick, VIEWPORT_RECOVERED, scene.name)
        explain(session.tick, '重启游戏后已确认 3D 庭院恢复')
