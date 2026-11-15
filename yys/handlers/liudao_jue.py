"""六道觉 main-loop dispatcher. State is owned by each execution, never module globals."""
from maaplus import CONTINUE, DONE
from ..liudao.jue_state import JueRun
from ..liudao.jue_screens import Screens
from ..steps.common import now


class JueHandler:
    def __init__(self, spec, settings):
        self.spec, self.settings, self.last_run = spec, settings, None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        run = tick.state.setdefault('liudao_jue', JueRun())
        self.last_run = run
        if run.started is None:
            run.started = run.phase_at = now(tick)
        if now(tick) - run.phase_at > self.settings.stuck_timeout_ms:
            raise TimeoutError(f'六道觉: {run.phase} did not advance')
        screen = Screens(tick, run, self.settings)
        if run.finishing:
            return DONE if screen.leave() is None else CONTINUE
        if run.completed >= self.settings.times or (run.stop_pending and not run.round.abandoned):
            run.finishing = True
            run.finish_reason = 'requested 极 clears reached' if run.completed >= self.settings.times else 'three low ratings'
            run.phase_at = now(tick)
            return CONTINUE
        # Failure settlement, resume skills, entry, islands, rewards, boss: source priority.
        for step in (screen.abandoned, screen.overlays, screen.pending, screen.settlement,
                     screen.skills, screen.entry, screen.islands, screen.shops,
                     screen.battle_island, screen.rewards, screen.boss, screen.battle_timeout):
            if step():
                break
        return CONTINUE
