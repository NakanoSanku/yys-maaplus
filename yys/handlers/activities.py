"""Small tasks share only lifecycle; distinct screens and policies remain explicit."""
import re
from maa.pipeline import JOCR
from maaplus import CONTINUE, DONE, UI
from ..activities.specs import SPECS
from ..activities.state import Run
from ..activities.screens import Screens
from ..steps.common import now


class ManualHandler:
    def __init__(self, spec, settings):
        self.spec, self.settings, self.last_run = spec, settings, None
        self.policy = SPECS[spec.key]
        label = settings.page_title or self.policy.label
        # Literal OCR page label; no regex supplied by config and no generic glyph marker.
        self.title = type(f'Round5_{spec.key}_UI', (UI,), {
            'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
        }).title

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        if not getattr(self.settings, 'enabled', True):
            raise ValueError(f'{self.spec.key}: disabled event; set enabled=true explicitly')
        if self.spec.key in ('monthly', 'event_phase2') and not self.settings.page_title.strip():
            raise ValueError(f'{self.spec.key}.page_title is required: the legacy event has no unique page marker')
        r = tick.state.setdefault(self.spec.key, Run())
        self.last_run = r
        if r.since is None:
            r.since = now(tick)
        timeout = self.settings.battle_timeout_ms if r.phase in ('BATTLE', 'THROW') else self.settings.wait_timeout_ms
        if now(tick) - r.since > timeout:
            raise TimeoutError(f'{self.spec.name}: {r.phase} did not advance')
        screen = Screens(tick, r, self.settings, self.spec.key, self.policy, self.title)
        if r.phase == 'LEAVE':
            return DONE if screen.leave() else CONTINUE
        if screen.overlays():
            return CONTINUE
        if self.spec.key == 'hyakki':
            screen.hyakki()
            return CONTINUE
        for step in (screen.results, screen.battle, screen.entry, screen.lobby, screen.challenge):
            if step():
                break
        return CONTINUE
