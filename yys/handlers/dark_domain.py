from maaplus import CONTINUE, DONE
from ..decisions.dark_domain import normal_targets
from ..dark_domain.state import Run
from ..dark_domain.screens import Screens
from ..steps.common import now


class DarkDomainHandler:
    def __init__(self, spec, settings):
        self.spec, self.settings, self.last_run = spec, settings, None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        r = tick.state.setdefault('dark_domain', Run())
        self.last_run = r
        if r.since is None:
            r.since = now(tick)
            r.targets = [] if self.settings.only_snake else normal_targets(
                self.settings.order, self.settings.first_domain, self.settings.second_domain)
        timeout = 240000 if r.phase == 'WAIT_ATTACK' else self.settings.battle_timeout_ms if r.phase == 'BATTLE' else self.settings.wait_timeout_ms
        if now(tick) - r.since > timeout:
            raise TimeoutError(f'狭间暗域: {r.phase} did not advance')
        screen = Screens(tick, r, self.settings)
        if screen.settlements() or screen.overlays():
            return CONTINUE
        if r.phase == 'RETURN':
            return DONE if screen.leave() else CONTINUE
        method = {'WAIT_ATTACK': 'wait_attack', 'OPEN_REPORT': 'open_report', 'SELECT': 'select',
                  'ACTION': 'action', 'MOVE': 'move', 'ENTER_BATTLE': 'enter_battle', 'BATTLE': 'battle'}[r.phase]
        getattr(screen, method)()
        return CONTINUE
