from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from fastapi.testclient import TestClient
from maaplus import App, TaskResult
from PIL import Image

from tests.test_console_worker_logs import _FakeRuntime, _wait_until
from yys import bootstrap
from yys.console import worker as worker_module
from yys.console.api import create_app
from yys.console.auth import LanAuthManager
from yys.console.device_input import DeviceInputConflict, SwipeInput, TapInput
from yys.console.discovery import adb_idle_input
from yys.console.models import DeviceConfig
from yys.console.service import ConsoleService

INPUT = '/api/devices/d1/input'
TAP = {'type': 'tap', 'x': 640, 'y': 360}
SWIPE = {'type': 'swipe', 'points': [[10, 20], [180, 240], [1279, 719]], 'duration_ms': 240}


@pytest.fixture
def console(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[device]\ninterval_ms=0\n[guards]\nauto_login=false\nrestart_on_disconnect=false\n', encoding='utf-8',
    )

    def register_mail(app, settings, overrides=None):
        return {'mail': (app.task('mail', lambda _: TaskResult.DONE), SimpleNamespace(completed=1))}

    monkeypatch.setattr(worker_module, 'register_tasks', register_mail)
    clock = [10.0]
    events = []
    monkeypatch.setattr(worker_module, 'time', SimpleNamespace(
        monotonic=lambda: clock[0], sleep=lambda seconds: events.append(('sleep', seconds)),
    ))
    image = BytesIO()
    Image.new('RGB', (16, 9)).save(image, 'PNG')
    png = image.getvalue()

    def send(device, workspace, gesture):
        assert workspace == tmp_path
        assert not service.pool.get(device.id)._lock.locked()
        with pytest.raises(bootstrap.DeviceLeaseBusy):
            with bootstrap.device_lease(f'hardware-{device.serial}'):
                pytest.fail('Input must hold the device lease')
        events.append(('input', gesture))

    def capture(*_):
        events.append(('capture',))
        return png

    def discovery(command, **_):
        return SimpleNamespace(returncode=0, stdout=f'hardware-{command[2]}')

    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=discovery,
                             idle_capture_fn=capture, idle_input_fn=send,
                             app_builder=lambda *, trace, **_: App.from_runtime(_FakeRuntime(), trace=trace))
    service.add_device({'id': 'd1', 'serial': 'sim-one'})
    try:
        yield service, service.pool.get('d1'), events, clock, png
    finally:
        service.close()


@pytest.mark.parametrize('state', ['running', 'starting', 'pausing', 'stopping'])
def test_automatic_states_block_input(console, state):
    service, worker, events, _, _ = console
    worker._set_state(state)
    with TestClient(create_app(service)) as client:
        response = client.post(INPUT, json=TAP)
    assert response.status_code == 409
    assert response.json()['detail'] == '任务运行中，先暂停再手动操作'
    assert events == []


@pytest.mark.parametrize('state', ['idle', 'error'])
def test_idle_input_uses_injected_adb_and_refreshes_preview(console, state, monkeypatch):
    service, worker, events, _, png = console
    worker._set_state(state)
    append = service.log_store.append

    def append_unlocked(*args, **kwargs):
        if kwargs.get('event') == 'device.input':
            assert not worker._lock.locked()
        return append(*args, **kwargs)

    monkeypatch.setattr(service.log_store, 'append', append_unlocked)
    with TestClient(create_app(service)) as client:
        result = client.post(INPUT, json=TAP)
        assert result.status_code == 200
        reply = result.json()
        assert reply['ok'] and reply['captured']
        screenshot = client.get('/api/devices/d1/screenshot')
        assert screenshot.content == png
        assert screenshot.headers['x-captured-at'] == reply['captured_at']
        logs = client.get('/api/devices/d1/logs').json()['entries']
        assert [entry['message'] for entry in logs if entry['event'] == 'device.input'] == ['手动点击 (640, 360)']
    assert events == [('input', TapInput((640, 360))), ('sleep', 0.3), ('capture',)]


@pytest.mark.parametrize('state', ['idle', 'error'])
def test_idle_input_keeps_controls_responsive_and_blocks_start_until_refreshed(console, state, monkeypatch):
    service, worker, _, _, _ = console
    send = worker._idle_input_fn
    capture = worker._idle_capture_fn
    sending, release_input = Event(), Event()
    refreshing, release_refresh = Event(), Event()

    def blocked_input(*args):
        send(*args)
        sending.set()
        assert release_input.wait(5)

    def blocked_capture(*args):
        refreshing.set()
        assert release_refresh.wait(5)
        return capture(*args)

    def check_manual_resume():
        with worker.check_manual_resume():
            pytest.fail('Manual resume must reject while input owns the device')

    monkeypatch.setattr(worker, '_idle_input_fn', blocked_input)
    monkeypatch.setattr(worker, '_idle_capture_fn', blocked_capture)
    monkeypatch.setattr(worker, 'MANUAL_INPUT_START_WAIT', 0)
    worker._set_state(state)
    service.enqueue('d1', task='mail', times=1)
    service.add_device({'id': 'd2', 'serial': 'sim-two'})
    service.enqueue('d2', task='mail', times=1)

    with ThreadPoolExecutor(max_workers=2) as executor:
        pending = executor.submit(worker.send_input, TapInput((640, 360)))
        try:
            assert sending.wait(3)
            assert executor.submit(worker.status_snapshot).result(timeout=0.5)['state'] == state
            assert executor.submit(worker.pause).result(timeout=0.5) == state
            with pytest.raises(DeviceInputConflict, match='设备正在手动操作'):
                executor.submit(worker.start).result(timeout=0.5)
            with pytest.raises(DeviceInputConflict, match='设备正在手动操作'):
                executor.submit(check_manual_resume).result(timeout=0.5)

            claim = Mock()
            assert not executor.submit(worker.interrupt, 'foster', claim).result(timeout=0.5)
            claim.assert_not_called()
            assert any('插队任务保留在队列中' in entry['message'] for entry in service.log_store.query('d1'))
            assert executor.submit(service.start_all).result(timeout=0.5) == ['d2']
            assert service.get_queue('d1')[0]['status'] == 'pending'

            release_input.set()
            assert refreshing.wait(3)
            with pytest.raises(DeviceInputConflict, match='设备正在手动操作'):
                executor.submit(worker.start).result(timeout=0.5)
        finally:
            release_input.set()
            release_refresh.set()
        assert pending.result(timeout=3)['captured']

    assert worker.start()
    worker.join(3)
    service.pool.get('d2').join(3)
    assert service.get_queue('d1')[0]['status'] == 'done'
    assert service.get_queue('d2')[0]['status'] == 'done'


def test_start_waits_for_a_manual_input_instead_of_dropping_the_run(console, monkeypatch):
    service, worker, _, _, _ = console
    send = worker._idle_input_fn
    sending, release_input = Event(), Event()

    def blocked_input(*args):
        send(*args)
        sending.set()
        assert release_input.wait(5)

    monkeypatch.setattr(worker, '_idle_input_fn', blocked_input)
    service.enqueue('d1', task='mail', times=1)

    with ThreadPoolExecutor(max_workers=2) as executor:
        pending = executor.submit(worker.send_input, TapInput((640, 360)))
        assert sending.wait(3)
        # A scheduled start that fires during the tap waits for it and then runs.
        starting = executor.submit(service.start_device, 'd1')
        assert not starting.done()
        release_input.set()
        assert pending.result(timeout=3)['ok']
        starting.result(timeout=3)

    worker.join(3)
    assert service.get_queue('d1')[0]['status'] == 'done'


def test_failed_idle_input_releases_start_gate(console, monkeypatch):
    service, worker, _, _, _ = console

    def fail(*_):
        raise RuntimeError('输入失败')

    monkeypatch.setattr(worker, '_idle_input_fn', fail)
    service.enqueue('d1', task='mail', times=1)
    with pytest.raises(RuntimeError, match='输入失败'):
        worker.send_input(TapInput((640, 360)))

    assert worker.start()
    worker.join(3)
    assert service.get_queue('d1')[0]['status'] == 'done'


def test_paused_input_uses_runtime_under_tick_lock(console):
    service, worker, events, clock, _ = console

    def swipe(*args, **kwargs):
        assert not worker._lock.locked() and worker._tick_lock.locked()
        assert args == (((10, 20), (180, 240), (1279, 719)), 240)
        path = kwargs['interpolation'](args[0])
        assert path[0] == (10, 20) and path[-1] == (1279, 719)
        events.append(('runtime-swipe',))
        return True

    runtime = SimpleNamespace(click=Mock(return_value=True), swipe=swipe,
                              screenshot=lambda: np.zeros((720, 1280, 3), dtype=np.uint8))
    with worker._lock:
        worker._state = 'paused'
        worker._active_app = SimpleNamespace(scheduler=SimpleNamespace(runtime=runtime), closed=False)
    with TestClient(create_app(service)) as client:
        with worker._tick_lock:
            busy = client.post(INPUT, json=TAP)
        assert busy.status_code == 409 and busy.json()['detail'] == '画面正忙'
        assert client.post(INPUT, json=TAP).json()['captured']
        runtime.click.assert_called_once_with((640, 360), pre_delay=0, post_delay=0)
        clock[0] += 1
        assert client.post(INPUT, json=SWIPE).json()['captured']
    assert events == [('sleep', 0.3), ('runtime-swipe',), ('sleep', 0.3)]


def test_resume_during_paused_input_waits_for_swipe_before_next_tick(console, monkeypatch):
    service, worker, _, _, _ = console
    first_tick, release_tick = Event(), Event()
    swiping, release_swipe, swipe_finished = Event(), Event(), Event()
    resumed_tick_attempted, resumed_tick_ran = Event(), Event()
    runtime = _FakeRuntime()

    def swipe(*args, **kwargs):
        swiping.set()
        assert release_swipe.wait(5)
        swipe_finished.set()
        return True

    runtime.swipe = swipe

    def tick(_):
        if not first_tick.is_set():
            first_tick.set()
            assert release_tick.wait(5)
            return TaskResult.CONTINUE
        assert swipe_finished.is_set()
        resumed_tick_ran.set()
        return TaskResult.DONE

    def register_mail(app, settings, overrides=None):
        return {'mail': (app.task('mail', tick), SimpleNamespace(completed=1))}

    run_tick = worker_module.ConsoleScheduler._tick

    def observe_tick(scheduler, task, execution):
        if swiping.is_set():
            resumed_tick_attempted.set()
        return run_tick(scheduler, task, execution)

    monkeypatch.setattr(worker, '_app_builder', lambda *, trace, **_: App.from_runtime(runtime, trace=trace))
    monkeypatch.setattr(worker_module, 'register_tasks', register_mail)
    monkeypatch.setattr(worker_module.ConsoleScheduler, '_tick', observe_tick)
    service.enqueue('d1', task='mail', times=1)
    assert worker.start()

    with ThreadPoolExecutor(max_workers=2) as executor:
        try:
            assert first_tick.wait(3)
            assert worker.pause() == 'pausing'
            release_tick.set()
            assert _wait_until(lambda: worker.status_snapshot()['state'] == 'paused', timeout=3)
            with worker._tick_lock:
                pass  # The pause state is published before the tick releases the lock.
            pending = executor.submit(worker.send_input, SwipeInput(((10, 20), (180, 240)), 240))
            assert swiping.wait(3)
            assert executor.submit(worker.pause).result(timeout=0.5) == 'paused'
            assert executor.submit(worker.resume).result(timeout=0.5) == 'running'
            assert resumed_tick_attempted.wait(3)
            assert not resumed_tick_ran.wait(0.1)
        finally:
            release_tick.set()
            release_swipe.set()
        assert pending.result(timeout=3)['ok']

    worker.join(3)
    assert resumed_tick_ran.is_set()
    assert service.get_queue('d1')[0]['status'] == 'done'


@pytest.mark.parametrize('payload', [
    {**TAP, 'x': -1}, {**TAP, 'y': 720}, {**TAP, 'x': 1280}, {**TAP, 'x': True}, {**TAP, 'y': '360'},
    {**TAP, 'x': 640.0}, {**TAP, 'type': 'click'}, {**SWIPE, 'points': [[1, 2]]},
    {**SWIPE, 'points': [[1, 2]] * 17}, {**SWIPE, 'points': [[1, 2], [3, 4, 5]]},
    {**SWIPE, 'points': [[1, 2], [3, -1]]}, {**SWIPE, 'duration_ms': 99},
    {**SWIPE, 'duration_ms': 3001}, {**SWIPE, 'duration_ms': 100.0},
])
def test_invalid_input_is_rejected(console, payload):
    service, _, events, _, _ = console
    with TestClient(create_app(service)) as client:
        assert client.post(INPUT, json=payload).status_code in (400, 422)
    assert events == []


def test_rate_limit_is_per_device(console):
    service, _, events, clock, _ = console
    service.add_device({'id': 'd2', 'serial': 'sim-two'})
    with TestClient(create_app(service)) as client:
        assert client.post(INPUT, json=TAP).status_code == 200
        clock[0] = 10.149
        assert client.post(INPUT, json=TAP).status_code == 429
        assert client.post('/api/devices/d2/input', json=TAP).status_code == 200
        clock[0] = 10.151
        assert client.post(INPUT, json=TAP).status_code == 200
    assert [event for event in events if event[0] == 'input'] == [('input', TapInput((640, 360)))] * 3


def test_rate_limit_measures_arrival_while_previous_input_refreshes(console, monkeypatch):
    service, _, events, clock, _ = console
    settling, arrived, release = Event(), Event(), Event()

    def wait_for_refresh(seconds):
        events.append(('sleep', seconds))
        settling.set()
        assert release.wait(3)

    def monotonic():
        current = clock[0]
        if settling.is_set():
            arrived.set()
        return current

    monkeypatch.setattr(worker_module.time, 'sleep', wait_for_refresh)
    monkeypatch.setattr(worker_module.time, 'monotonic', monotonic)
    with TestClient(create_app(service)) as client, ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(client.post, INPUT, json=TAP)
        try:
            assert settling.wait(3)
            clock[0] += 0.1
            second = executor.submit(client.post, INPUT, json=TAP)
            assert arrived.wait(3)
            clock[0] += 0.3
        finally:
            release.set()
        assert first.result(timeout=3).status_code == 200
        assert second.result(timeout=3).status_code == 429
    assert events == [('input', TapInput((640, 360))), ('sleep', 0.3), ('capture',)]


def test_lease_conflict_returns_reason_without_input(console):
    service, _, events, _, _ = console
    with TestClient(create_app(service)) as client, bootstrap.device_lease('hardware-sim-one'):
        response = client.post(INPUT, json=TAP)
    assert response.status_code == 409
    assert '正在使用设备' in response.json()['detail']
    assert events == []


def test_idle_input_checks_state_again_after_identity_lookup(console, monkeypatch):
    service, worker, events, _, _ = console
    resolving, release_lookup = Event(), Event()
    release_worker = Event()

    def lookup(_):
        resolving.set()
        assert release_lookup.wait(3)
        return 'hardware-sim-one'

    monkeypatch.setattr(worker, '_identity_resolver', lookup)
    monkeypatch.setattr(worker, '_run_loop', lambda *_: release_worker.wait(3))
    with TestClient(create_app(service)) as client, ThreadPoolExecutor(max_workers=1) as executor:
        response = executor.submit(client.post, INPUT, json=TAP)
        try:
            assert resolving.wait(3)
            assert worker.start()
        finally:
            release_lookup.set()
            release_worker.set()
        assert response.result(timeout=3).status_code == 409
    assert events == []


def test_input_success_reports_failed_refresh_separately(console, monkeypatch):
    service, worker, events, _, _ = console

    def fail(**_):
        raise RuntimeError('刷新错误')

    monkeypatch.setattr(worker, 'capture_screenshot', fail)
    with TestClient(create_app(service)) as client:
        result = client.post(INPUT, json=TAP)
    assert result.status_code == 200
    assert result.json() == {'ok': True, 'captured': False, 'skipped': True, 'reason': 'capture_failed',
                             'message': '刷新错误', 'captured_at': ''}
    assert events == [('input', TapInput((640, 360))), ('sleep', 0.3)]


def test_paired_phone_can_operate_a_device_in_manual_hold(console):
    service, worker, events, _, _ = console
    hold = {'run_id': 'manual-run', 'task_name': '测试任务', 'reason': '请手动处理'}
    with service._lock:
        service._manual_holds['d1'] = hold
    auth = LanAuthManager(lan=True)
    app = create_app(service, auth_manager=auth, lan_ips=['192.168.1.10'])
    with TestClient(app, client=('192.168.1.50', 1234)) as phone:
        assert phone.post(INPUT, json=SWIPE).status_code == 401
        assert events == []
        paired = phone.post('/api/auth/pair', json={'token': auth.pairing_token})
        assert paired.status_code == 200 and not paired.json()['can_admin']
        assert phone.post(INPUT, json=SWIPE).json()['captured']
    assert events[0] == ('input', SwipeInput(((10, 20), (180, 240), (1279, 719)), 240))
    assert worker.status_snapshot()['state'] == 'idle'
    assert service.list_devices()[0]['manual_hold'] == hold


@pytest.mark.parametrize('gesture, expected', [
    (TapInput((640, 360)), ['tap', '960', '540']),
    (SwipeInput(((0, 0), (123, 456), (900, 600)), 300), ['swipe', '0', '0', '1350', '900', '300']),
])
def test_adb_scales_using_oriented_override_size(tmp_path, gesture, expected):
    device = DeviceConfig(id='d1', name='测试模拟器', serial='sim-one')
    calls = []
    output = iter([
        'Physical size: 1440x2560\nOverride size: 1080x1920',
        '  Display: mDisplayId=2\n    init=640x480 cur=640x480\n'
        '  Display: mDisplayId=0\n    init=1440x2560 cur=1920x1080 app=1920x1080',
        '',
    ])

    def runner(command, **_):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout=next(output), stderr='')

    adb_idle_input(device, tmp_path, gesture, runner=runner)
    assert calls == [
        ['adb', '-s', 'sim-one', 'shell', 'wm', 'size'],
        ['adb', '-s', 'sim-one', 'shell', 'dumpsys', 'window', 'displays'],
        ['adb', '-s', 'sim-one', 'shell', 'input', *expected],
    ]


def test_idle_gestures_reuse_display_size_until_device_changes(tmp_path):
    device = DeviceConfig(id='d1', name='测试模拟器', serial='fake-a')
    commands = []
    def runner(command, **_):
        commands.append(command)
        output = 'Physical size: 1280x720' if command[-2:] == ['wm', 'size'] else ''
        return SimpleNamespace(returncode=0, stdout=output, stderr='')
    gesture = TapInput((640, 360))
    adb_idle_input(device, tmp_path, gesture, runner=runner)
    adb_idle_input(device, tmp_path, gesture, runner=runner)
    assert [cmd[4] for cmd in commands] == ['wm', 'dumpsys', 'input', 'input']
    device.serial = 'fake-b'
    adb_idle_input(device, tmp_path, gesture, runner=runner)
    assert [cmd[4] for cmd in commands[-3:]] == ['wm', 'dumpsys', 'input']
