"""Dark-world evidence is real; only the recovery transport is replayed."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from maaplus import DONE, TaskFailedError
import pytest

from tests.fakes import FakeDevice, Frame, evidence
from yys.guards import make_recovery
from yys.navigation import NavigationApp, create_navigator
from yys.profiler import RunProfiler
from yys.replay_device import load_frame
from yys.settings import Settings
from yys.viewport import VIEWPORT_BLACK, VIEWPORT_RECOVERED, ViewportRecoveryRequired, dark_viewport
from yys.viewport_recovery import ViewportRecovery


def test_replay_a_real_3d_black_frame_and_a_normal_night_skin():
    folder = Path('tests/fixtures/live/viewport_recovery')
    dark = load_frame(folder / 'capture-viewport-black.png')
    night = load_frame(folder / 'capture-viewport-night.png')
    assert dark_viewport(dark)
    assert not dark_viewport(night)


@pytest.mark.parametrize('mode', ['soft', 'hard', 'hold', 'no_hud'])
def test_viewport_recovery_is_bounded_and_tracks_only_confirmed_black_hud(monkeypatch, fake_clock, mode):
    home = evidence(('courtyard', '庭院灯笼_加成'), ('courtyard', '式神录入口'))
    roster = evidence(('preset', '式神录标题'), ('preset', '式神录返回'))
    frames = [Frame('night', home), Frame('black-hidden'), Frame('black', home, 'roster'),
              Frame('roster', roster, 'night' if mode == 'soft' else 'black')]
    device = FakeDevice(frames, 'black-hidden' if mode == 'no_hud' else 'black', clock=fake_clock)
    monkeypatch.setattr('yys.viewport_recovery.dark_viewport', lambda image: image['frame'].startswith('black'))
    monkeypatch.setattr('yys.viewport.dark_viewport', lambda image: image['frame'].startswith('black'))

    def start_app(package):
        device.current = 'night'
        return device.job('start_app', package)

    device.controller.post_start_app = start_app
    profiler = RunProfiler()
    device.trace = SimpleNamespace(profiler=profiler, write=lambda event, **fields: profiler.event(event, fields))
    settings = Settings()
    settings = replace(settings, device=replace(settings.device, package='offline.game'),
                       guards=replace(settings.guards, restart_on_disconnect=mode == 'hard', auto_login=mode == 'hard'))
    navigator = create_navigator(settings)
    app = NavigationApp.from_runtime(device, navigator=navigator)
    viewport = ViewportRecovery(settings, navigator, restart=lambda cfg: make_recovery(cfg, restart=True, require_rendered=True),
                               squad_bound=lambda: False)
    app.guard('3D 视口恢复', viewport, priority=905, cadence=0, max_consecutive=None)
    app.task('黑屏回放', lambda _tick: DONE, timeout=40_000, retries=0).submit()
    if mode == 'hold':
        with pytest.raises(TaskFailedError) as failed:
            app.run(interval=0, raise_on_failure=True)
        assert isinstance(failed.value.failures[0].error, ViewportRecoveryRequired)
    else:
        app.run(interval=0, raise_on_failure=True)
    names = [name for name, _ in device.actions]
    assert names == {'soft': ['black', 'roster'], 'hard': ['black', 'roster'] * 2 + ['stop_app', 'start_app'],
                     'hold': ['black', 'roster'] * 2, 'no_hud': []}[mode]
    assert profiler.anomalies[(VIEWPORT_BLACK, 'COURTYARD', None)] == int(mode != 'no_hud')
    assert profiler.anomalies[(VIEWPORT_RECOVERED, 'COURTYARD', None)] == int(mode in ('soft', 'hard'))
