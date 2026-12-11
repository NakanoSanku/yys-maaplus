"""Offline coverage for opt-in, instance-local emulator recovery."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from maaplus import App

from tests.fakes import Frame, evidence
from tests.test_battle import solo_device
from yys import bootstrap
from yys.console.service import ConsoleService
from yys.emulator_power import EmulatorPower
from yys.emulators import Instance
from yys.guards import register_guards
from yys.navigation import create_navigator
from yys.profiler import RunProfiler
from yys.ui import locator


def replay_pixels():
    capture = next(Path('tests/fixtures/live/courtyard').glob('*.png'))
    with Image.open(capture) as image:
        return np.asarray(image.convert('RGB'))


def test_frozen_restart_requires_two_spaced_reports_and_fresh_frames():
    pixels = replay_pixels()
    now = [1]
    profiler = RunProfiler(clock=lambda: now[0])
    profiler.frame(pixels)
    for second in (2, 4, 10, 22):
        now[0] = second
        profiler.frame(pixels)
    assert profiler.stall() == 'SCREEN_FROZEN_NO_INPUT'
    assert profiler.stall() == 'SCREEN_FROZEN_NO_INPUT'
    assert not profiler.confirmed_frozen()
    now[0] = 28
    profiler.frame(pixels)
    assert profiler.stall() == 'SCREEN_FROZEN_NO_INPUT'
    assert profiler.confirmed_frozen()
    now[0] = 35
    assert not profiler.confirmed_frozen()
    profiler.frame(pixels)
    profiler.event('controller.action', {'action': 'click', 'point': (10, 10)})
    assert not profiler.confirmed_frozen()
    assert profiler.stall() == 'INPUT_INEFFECTIVE'


def test_opt_in_auto_mute_uses_only_the_selected_live_instance(tmp_path, monkeypatch):
    target = Instance('ld', 2, 'Selected', '127.0.0.1:5559', True, 1234)
    neighbour = Instance('ld', 3, 'Other', '127.0.0.1:5561', True, 4321)
    adapter = SimpleNamespace(instances=lambda: [target, neighbour])
    power = EmulatorPower(tmp_path, resolver=lambda address: (adapter, target) if address == target.address else None)
    calls = []
    applied = Event()

    def mute(pids, active):
        calls.append((pids, active))
        applied.set()
        return 1

    monkeypatch.setattr('yys.window_manager.mute_processes', mute)
    device = SimpleNamespace(identity='isolated', serial=target.address)
    try:
        assert not power.mute_on_takeover(device)
        with pytest.raises(ValueError):
            power.configure({'auto_mute_on_start': True}, confirm=False)
        power.configure({'auto_mute_on_start': True}, confirm=True)
        assert not power.mute_on_takeover(SimpleNamespace(identity='isolated', serial='127.0.0.1:9999'))
        assert power.mute_on_takeover(device)
        assert applied.wait(2)
        assert calls == [({1234}, True)]
    finally:
        power.close()


@pytest.mark.parametrize('enabled', [False, True])
def test_worker_resumes_only_unplayed_rounds_after_a_frozen_solo_setup(tmp_path, monkeypatch, fake_clock, enabled):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path / 'config.toml').write_text(
        '[device]\ninterval_ms=0\n[guards]\nauto_login=false\nrestart_on_disconnect=false\n'
        '[solo]\nsoul_stage="悲鸣"\nbuffs=[]\npreset_enabled=false\nlock_team=false\n', encoding='utf8')
    first, resumed = solo_device(3, fake_clock), solo_device(1, fake_clock)
    stage = evidence(('soul_selection', '御魂页标题'), ('solo_challenge', '八岐大蛇已选')) | {
        id(locator('solo_challenge', '御魂层数列表')): {'box': (129, 318, 76, 34), 'text': '悲鸣'},
        id(locator('solo_challenge', '选中层数色带')): (193, 318, 25, 25),
    }
    for replay in (first, resumed):
        for frame in replay.frames.values():
            if frame.name.startswith('challenge') or frame.name == 'end':
                frame.hits.update(stage)
    first.frames['challenge2'].after_captures = (1, 'frozen')
    first.frames['frozen'] = Frame('frozen')
    builds, restarts = [], []
    pixels = replay_pixels()

    def build(**kwargs):
        device = first if not builds else resumed
        builds.append(device)
        trace = kwargs['trace']
        trace.profiler = RunProfiler(clock=lambda: fake_clock[0])
        if device is first:
            capture = first.screenshot

            def observe():
                frame = capture()
                if frame['frame'] == 'frozen':
                    trace.profiler.frame(pixels)
                    if first.scene_captures == 12:
                        trace.profiler.stall()
                return frame

            first.screenshot = observe
        settings = kwargs['settings']
        app = App.from_runtime(device, navigator=create_navigator(settings), trace=trace)
        register_guards(app, settings)
        return app

    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **k: None, app_builder=build)
    instance = Instance('ld', 2, 'Offline', '127.0.0.1:5559', True, 1234)
    adapter = SimpleNamespace(restart=lambda index: restarts.append(('restart', index)), adb_path=lambda: 'offline-adb')
    service.pool.power.resolve = lambda *a, **kw: (adapter, instance)
    monkeypatch.setattr('yys.emulator_power.read_boot_id', lambda *_: '87a52aba-3302-4864-9877-a42ef1972466')
    monkeypatch.setattr('yys.emulator_power.wait_for_boot', lambda path, address, **_: restarts.append((path, address)))
    try:
        service.pool.power.configure({'restart_on_frozen': enabled}, confirm=True)
        service.add_device({'id': 'isolated', 'serial': 'fake-serial'})
        original = service.enqueue('isolated', task='solo', times=3)
        service.start_device('isolated')
        service.pool.get('isolated').join(10)
        outcome, = service.get_queue('isolated')
        assert outcome['id'] == original['id'], outcome
        assert sum(name.startswith('challenge') for name, _ in first.actions) == 2
        if not enabled:
            assert outcome['status'] == 'failed' and outcome['completed'] == 2
            assert not restarts
        else:
            assert (outcome['status'], outcome['completed'], outcome['progress_target']) == ('done', 3, 3), outcome
            assert outcome['resume_checkpoint']['frozen_restarts'] == 1
            assert sum(name.startswith('challenge') for name, _ in resumed.actions) == 1
            assert restarts == [('restart', 2), ('offline-adb', instance.address)]
    finally:
        service.close()
