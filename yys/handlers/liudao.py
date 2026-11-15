"""六道之门·月之海 handler: one screen step per tick, in the Auto.js main-loop priority."""
from maaplus import CONTINUE, DONE
from ..liudao import screens
from ..liudao.state import Run
from ..steps.common import now


class LiudaoHandler:
    def __init__(self, spec, settings):
        self.spec = spec
        self.settings = settings
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        if 'liudao' not in tick.state:
            tick.state['liudao'] = Run()
            tick.state['liudao_active'] = now(tick)
        run = tick.state['liudao']
        self.last_run = run
        if run.finishing:
            left = screens.leave(tick)
            if left is None:
                return DONE
            return self.progress(tick, left)
        if run.completed >= self.settings.times:
            return self.finish(run, 'requested 极 clears reached')
        if run.stop_pending and run.round.opened is False and screens.hit(tick, '攻略'):
            return self.finish(run, 'three low ratings in a row')
        steps = (
            lambda: screens.overlays(tick, run, self.settings),
            lambda: screens.settlement(tick, run),
            lambda: screens.reward(tick, run),
            lambda: screens.boss_timeout(tick, run, self.settings),
            lambda: screens.entry(tick),
            lambda: screens.midway(tick, run) if run.stop_pending is False else False,
            lambda: screens.opening(tick, run) if run.stop_pending is False else False,
            lambda: screens.select_island(tick, run),
            lambda: screens.battle_island(tick, run),
            lambda: screens.rest_island(tick, run),
            lambda: screens.chaos_island(tick, run),
            lambda: screens.mystic_island(tick, run),
            lambda: screens.boss(tick, run),
        )
        for step in steps:
            if step():
                return self.progress(tick, True)
        return self.progress(tick, False)

    def progress(self, tick, acted):
        if acted:
            tick.state['liudao_active'] = now(tick)
        elif now(tick) - tick.state['liudao_active'] > self.settings.stuck_timeout_ms:
            raise TimeoutError('六道椒图：长时间没有可识别的界面或可执行的动作，停止待人工检查')
        return CONTINUE

    def finish(self, run, reason):
        run.finishing = True
        run.finish_reason = reason
        return CONTINUE
