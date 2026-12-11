"""Approved event descriptions use the same battle lifecycle and two-frame input gate as monthly."""
from dataclasses import replace
from pathlib import Path

from ..steps import settlement_blocked
from ..ui import locator
from ..ui.screens.activities.monthly_challenge_1 import declarative_markers
from .activities import ManualHandler, Screens, Spec


class PendingEventHandler:
    """A queue registers its other tasks up front. Open the approved package only on submission."""
    def __init__(self, spec, config, settings, workspace):
        self.spec, self.config, self.settings = spec, config, settings
        self.workspace, self.handler = workspace or Path.cwd(), None

    @property
    def last_run(self):
        return self.handler.last_run if self.handler else None

    @property
    def completed(self):
        return self.handler.completed if self.handler else 0

    def __call__(self, tick):
        if self.handler is None:
            from ..plugins import EventStore
            host = EventStore(self.workspace).selected(self.settings)
            self.handler = host.register_task(self.spec, self.config)
        return self.handler(tick)


class DeclarativeScreens(Screens):
    def __init__(self, tick, run, settings, policy, markers):
        super().__init__(tick, run, settings, policy, markers['title'])
        self.markers = markers

    def hit(self, key):
        return self.tick.match(self.markers[key]) if key in self.markers else None

    def press(self, key, *, limit=6):
        hit = self.hit(key)
        if not hit or not hit.box:
            self.r.gate.previous = None
            return False
        return self.r.gate.target(self.tick, ('event', key), tuple(hit.box), limit=limit)

    def entry(self):
        if self.r.active or self.page() or not self.hit('entry_title') or not self.hit('entry'):
            return False
        self.press('entry')
        return True

    def overlays(self):
        if self.tick.match(locator('活动', '限购界面')):
            self.stop('活动门票不足，已停在限购页面')
            return True
        for key, reason in (('no_tickets', '活动门票不足'), ('limit', '已达活动上限'), ('fatigue', '活动疲劳')):
            if self.hit(key):
                self.stop(reason)
                return True
        return False

    def observe_settlement(self):
        for key in ('failure', 'settlement'):
            if not self.hit(key):
                continue
            if settlement_blocked(self.tick):
                return True
            if not self.r.entered:
                self.r.entered = True
                self.r.attacks += 1
            self.r.failed |= key == 'failure'
            self.r.victory_seen |= key == 'settlement'
            self.r.result_seen = True
            self.phase('RESULT')
            self.press(key)
            return True
        return super().observe_settlement()


class DeclarativeEventHandler(ManualHandler):
    screens_type = DeclarativeScreens
    def __init__(self, spec, config, event):
        self.event = event
        self.policy = Spec('活动', ('challenge',), ('活动结算', '活动获得奖励'),
                           ('locked',) if 'locked' in event.markers else (),
                           ('unlocked',) if 'unlocked' in event.markers else ())
        self.settings = replace(config, times=min(config.times, event.max_runs),
                                preset_enabled=bool(event.preset), preset=event.preset or config.preset,
                                timed_exit=bool(event.timed_exit_ms), timed_exit_ms=event.timed_exit_ms or 120000)
        self.spec, self.last_run = spec, None
        self.markers = declarative_markers(event)

    def make_screens(self, tick, run):
        return self.screens_type(tick, run, self.settings, self.policy, self.markers)
