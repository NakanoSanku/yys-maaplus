"""Worker lifecycle, cooperative pausing/stopping/skipping, screenshot lock, and log WS tests."""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
import threading
import time
from types import SimpleNamespace

from maaplus import App, TaskResult
import numpy as np
import pytest

from yys import bootstrap
from yys.console import service as service_mod
from yys.console import worker as worker_mod
from yys.console.logs import ConsoleTraceSession, DeviceLogStore, EventBroadcaster
from yys.console.models import QueueItem, write_json
from yys.console.service import ConsoleService
from yys.handlers.dark_domain import Run as DomainRun, Target
from yys.handlers.digui import DiguiRun
from yys.handlers.raid import RaidRun
from yys.progress import task_counts


class _FakeRuntime:
    def __init__(self, trace=None):
        self.tasker = None
        self.controller = None
        self.resource = None
        self.debug = None
        self.trace = trace
        self.closed = False
        self.screenshot_calls = 0

    def screenshot(self):
        self.screenshot_calls += 1
        return np.zeros((720, 1280, 3), dtype=np.uint8)

    def stop(self):
        pass

    def close(self):
        self.closed = True


def _wait_until(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


@pytest.mark.parametrize(('run', 'expected'), [
    (RaidRun(completed=2, target=7), (2, 9)),
    (DomainRun(completed=2, targets=[Target(None, '精英')]), (2, None)),
    (DiguiRun(completed=1, remaining=1, progress_target=2), (1, 2)),
])
def test_console_task_counts_follow_the_confirmed_run(run, expected):
    handler = SimpleNamespace(completed=0, settings=SimpleNamespace(times=9), last_run=run)
    assert task_counts(handler) == expected


def test_old_queue_rows_recover_only_recorded_targets_and_reset_on_replay():
    raw = dict(id='item', task='digui', times=9, completed=2, status='done')
    assert QueueItem.from_dict(raw).progress_target is None
    item = QueueItem.from_dict({**raw, 'result': {'details': {'target': 2}}})
    assert item.progress_target == 2
    ConsoleService._reset_queue_item(item)
    assert (item.completed, item.progress_target, item.times) == (0, None, 9)


def test_worker_reuses_bundle_between_queue_starts_and_reloads_an_edit(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[guards]\nauto_login = false\nrestart_on_disconnect = false\n', encoding='utf-8',
    )
    bundle = tmp_path / 'resource'
    bundle.mkdir()
    asset = bundle / 'marker.png'
    asset.write_bytes(b'original')
    loaded, used = [], []
    opened, leased = [], []

    def load_bundle(path):
        assert path == bundle
        resource = object()
        loaded.append(resource)
        return resource

    def connect(settings, *, serial):
        probe = SimpleNamespace(succeeded=True)
        controller = SimpleNamespace(connected=True, post_screencap=lambda: SimpleNamespace(wait=lambda: probe))
        opened.append(controller)
        adb = bootstrap.shutil.which(settings.device.adb_path) or settings.device.adb_path
        return controller, serial, adb

    def build_app(settings, *, serial, debug_images, trace, resource_loader, connection_loader, workspace_dir):
        assert workspace_dir == tmp_path
        runtime = _FakeRuntime(trace=trace)
        runtime.resource = resource_loader()
        used.append(runtime.resource)
        leased.append(connection_loader(settings, serial=serial)[0])
        return App.from_runtime(runtime, trace=trace), serial, 'adb'

    def register_mail(app, settings, overrides=None):
        return {'mail': (app.task('mail', lambda tick: TaskResult.DONE), SimpleNamespace(completed=1, result=None))}

    monkeypatch.setattr(bootstrap, 'load_resource', load_bundle)
    monkeypatch.setattr(bootstrap, 'connect_device', connect)
    monkeypatch.setattr(worker_mod, 'QueueResourceCache', lambda: bootstrap.QueueResourceCache(bundle))
    monkeypatch.setattr(worker_mod, '_build_app', build_app)
    monkeypatch.setattr(worker_mod, 'register_tasks', register_mail)

    svc = ConsoleService(workspace_dir=tmp_path, start_scheduler=False,
                         discovery_runner=lambda *a, **kw: SimpleNamespace(returncode=0, stdout='offline-cache-test'))
    try:
        svc.add_device({'id': 'dev1', 'name': 'Test device', 'serial': 'cache-offline'})
        worker = svc.pool.get('dev1')
        for attempt in range(3):
            if attempt == 2:
                asset.write_bytes(b'updated marker')
            svc.enqueue('dev1', task='mail', times=1)
            if attempt == 0:
                svc.enqueue('dev1', task='mail', times=1)
            svc.start_device('dev1')
            worker.join(timeout=5.0)
            assert worker.status_snapshot()['state'] == 'idle'
            assert svc.get_queue('dev1')[-1]['status'] == 'done'
        assert len(loaded) == 2
        assert used == [loaded[0], loaded[0], loaded[0], loaded[1]]
        assert len(opened) == 3
        assert leased[0] is leased[1] is opened[0]
        assert leased[2] is opened[1] and leased[3] is opened[2]
    finally:
        svc.close()
    assert worker._resource_cache is None


def test_worker_pausing_paused_stop_skip_and_screenshot_sync(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[device]\nserial = "127.0.0.1:16384"\npackage = "com.netease.onmyoji"\n[guards]\nauto_login = false\nrestart_on_disconnect = false\n',
        encoding='utf-8',
    )

    entered_tick = threading.Event()
    release_tick = threading.Event()
    yys_logger = logging.getLogger('yys.test_worker')
    runtimes = []

    def app_builder(*, device, settings, debug_images, trace):
        rt = _FakeRuntime(trace=trace)
        runtimes.append(rt)
        return App.from_runtime(rt, trace=trace)

    handlers: dict[str, SimpleNamespace] = {}

    def fake_register_tasks(app, settings, overrides=None):
        result_map = {}

        def make_pair(key, total_ticks):
            run = SimpleNamespace(completed=0, target=7, progress_target=total_ticks)
            handler = SimpleNamespace(completed=0, last_run=run, result=None)
            handlers[key] = handler

            def on_tick(tick):
                yys_logger.info('running tick for %s step=%s', key, run.completed + 1)
                if key == 'solo' and run.completed == 0:
                    entered_tick.set()
                    release_tick.wait(timeout=3.0)
                run.completed += 1
                if run.completed >= total_ticks:
                    return TaskResult.DONE
                return TaskResult.CONTINUE

            handle = app.task(key, on_tick)
            result_map[key] = (handle, handler)

        make_pair('solo', 2)
        make_pair('awakening', 2)
        make_pair('spirit', 1)
        return result_map

    monkeypatch.setattr(worker_mod, 'register_tasks', fake_register_tasks)

    svc = ConsoleService(
        workspace_dir=tmp_path,
        app_builder=app_builder,
        start_scheduler=False,
        discovery_runner=lambda *a, **kw: None,
    )
    try:
        dev = svc.add_device({
            'id': 'dev1',
            'name': 'MuMu 1',
            'serial': '127.0.0.1:16384',
            'identity': 'ID_1',
        })
        svc.enqueue(dev['id'], task='solo', times=3)
        svc.enqueue(dev['id'], task='awakening', times=2)

        queue_writes = []

        def track_write(path, value, **kwargs):
            write_json(path, value, **kwargs)
            if path == svc._queues_path:
                queue_writes.append(value['queues'][dev['id']])

        monkeypatch.setattr(service_mod, 'write_json', track_write)
        svc.start_device(dev['id'])
        assert entered_tick.wait(timeout=3.0), (
            f"queue={svc.get_queue(dev['id'])}, snap={svc.pool.get(dev['id']).status_snapshot()}"
        )
        initial_save, = queue_writes
        assert initial_save[0]['run_id'] == runtimes[0].trace.run_id
        assert runtimes[0].trace.path.is_file()

        # While blocked in tick: screenshot must cleanly skip due to busy tick
        busy_cap = svc.capture_screenshot(dev['id'])
        assert busy_cap['skipped'] is True
        assert busy_cap['reason'] == 'tick_busy'

        # The home preview sees the frame used by the blocked tick and encodes it once.
        encode = worker_mod.encode_screenshot_png
        encoded = []

        def count_encoding(image):
            encoded.append(image)
            return encode(image)

        monkeypatch.setattr(worker_mod, 'encode_screenshot_png', count_encoding)
        reads = runtimes[0].screenshot_calls
        preview = svc.capture_screenshot(dev['id'], use_task_frame=True)
        assert preview['captured']
        assert svc.capture_screenshot(dev['id'], use_task_frame=True) == preview
        assert runtimes[0].screenshot_calls == reads and len(encoded) == 1

        # Calling pause mid-tick enters `pausing`, NOT `paused` yet
        snap_pausing = svc.pause_device(dev['id'])
        assert snap_pausing['state'] == 'pausing'

        # Release the tick: worker settles cleanly into `paused`
        release_tick.set()
        assert _wait_until(lambda: svc.pool.get(dev['id']).status_snapshot()['state'] == 'paused')
        current = svc.pool.get(dev['id']).status_snapshot()['current_item']
        assert (current['completed'], current['progress_target'], current['times']) == (1, 2, 3)

        # Between ticks while paused: screenshot must capture cleanly via existing controller
        worker = svc.pool.get(dev['id'])

        def encode_between_ticks(image):
            assert worker._tick_lock.acquire(blocking=False)
            worker._tick_lock.release()
            return encode(image)

        monkeypatch.setattr(worker_mod, 'encode_screenshot_png', encode_between_ticks)
        reads = runtimes[0].screenshot_calls
        cap = svc.capture_screenshot(dev['id'], use_task_frame=True)
        assert cap['captured'] is True
        assert cap['skipped'] is False
        assert runtimes[0].screenshot_calls == reads + 1
        png, _ts = svc.get_screenshot_png(dev['id'])
        assert png is not None and png.startswith(b'\x89PNG')

        # Resume and wait for queue to finish both items
        svc.resume_device(dev['id'])
        assert _wait_until(lambda: svc.pool.get(dev['id']).status_snapshot()['state'] == 'idle')
        queue = {q['task']: q for q in svc.get_queue(dev['id'])}
        assert queue['solo']['status'] == 'done'
        assert (queue['solo']['completed'], queue['solo']['progress_target']) == (2, 2)
        assert queue['awakening']['status'] == 'done'

        # Verify logs were captured for dev1 with task name
        logs = svc.query_logs(dev['id'], limit=100)
        assert not any('running tick for solo' in entry['message'] for entry in logs)
        assert any(entry['event'] == 'task.done' for entry in logs)
    finally:
        release_tick.set()
        svc.close()


def test_worker_stop_leaves_pending_and_skip_advances(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[device]\nserial = "127.0.0.1:16384"\npackage = "com.netease.onmyoji"\n[guards]\nauto_login = false\nrestart_on_disconnect = false\n',
        encoding='utf-8',
    )

    solo_entered = threading.Event()
    release_solo = threading.Event()

    def app_builder(*, device, settings, debug_images, trace):
        app = App.from_runtime(_FakeRuntime(trace=trace), trace=trace)
        app.guard('截图尺寸', bootstrap.resolution_guard)
        return app

    def fake_register_tasks(app, settings, overrides=None):
        def solo_tick(tick):
            solo_entered.set()
            release_solo.wait(timeout=2.0)
            raise RuntimeError('native recognition interrupted')

        def spirit_tick(tick):
            return TaskResult.DONE

        return {
            'solo': (app.task('单人副本', solo_tick), SimpleNamespace(completed=1, result=None)),
            'spirit': (app.task('spirit', spirit_tick), SimpleNamespace(completed=1, result=None)),
        }

    monkeypatch.setattr(worker_mod, 'register_tasks', fake_register_tasks)

    svc = ConsoleService(
        workspace_dir=tmp_path,
        app_builder=app_builder,
        start_scheduler=False,
        discovery_runner=lambda *a, **kw: None,
    )
    try:
        dev = svc.add_device({'id': 'd1', 'name': 'D1', 'serial': '127.0.0.1:16384', 'identity': 'SAME'})
        q1 = svc.enqueue('d1', task='solo', times=5)
        q2 = svc.enqueue('d1', task='spirit', times=1)

        # Test skip: skipping active `solo` runs `spirit` next
        svc.start_device('d1')
        assert solo_entered.wait(timeout=3.0)
        res = svc.skip_device('d1')
        assert res['skipped'] is True
        release_solo.set()
        assert _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'idle')
        items = {q['id']: q for q in svc.get_queue('d1')}
        assert items[q1['id']]['status'] == 'skipped'
        assert items[q1['id']]['error'] == 'skipped by user'
        history = next(h for h in svc.list_history(device_id='d1') if h['task'] == 'solo')
        assert (history['outcome'], history['reason']) == ('skipped', 'skipped by user')
        report = Path(items[q1['id']]['report_path'])
        assert history['report_path'] == str(report)
        image = svc.get_failure_image('d1', items[q1['id']]['run_id'], report.parent.name)
        assert image is not None and 'last-frame' in image.name
        assert items[q2['id']]['status'] == 'done'

        # Test stop: stopping active task leaves remaining pending items intact
        solo_entered.clear()
        release_solo.clear()
        q3 = svc.enqueue('d1', task='solo', times=5)
        q4 = svc.enqueue('d1', task='spirit', times=1)
        svc.start_device('d1')
        assert solo_entered.wait(timeout=3.0)
        stopping = svc.stop_device('d1')
        assert stopping['state'] in ('stopping', 'idle')
        release_solo.set()
        assert _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'idle')
        items2 = {q['id']: q for q in svc.get_queue('d1')}
        assert items2[q3['id']]['status'] == 'cancelled'
        assert items2[q4['id']]['status'] == 'pending'
        for row, event in ((items[q1['id']], 'task.skipped'), (items2[q3['id']], 'task.cancelled')):
            run = tmp_path / '.maaplus/runs' / row['run_id']
            records = [json.loads(line) for line in (run / 'run.jsonl').read_text(encoding='utf-8').splitlines()]
            assert [r['event'] for r in records if r['event'] in ('task.failed', 'task.cancelled', 'task.skipped')] == [event]
            assert list((run / 'skips').glob('*/summary.md')) == ([report] if event == 'task.skipped' else [])

        failure = svc.enqueue('d1', task='solo', times=5)
        svc.start_device('d1')
        assert _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'idle')
        first_error = svc.list_devices()[0]
        assert first_error['last_error'] == 'native recognition interrupted'
        failed = next(row for row in svc.get_queue('d1') if row['id'] == failure['id'])
        assert failed['error'] == first_error['last_error']
        assert first_error['last_error_run_id'] == failed['run_id']
        assert first_error['last_error_task'] == failed['task_name']

        repeated = svc.enqueue('d1', task='solo', times=5)
        svc.start_device('d1')
        assert _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'idle')
        repeated_row = next(row for row in svc.get_queue('d1') if row['id'] == repeated['id'])
        stored = json.loads((tmp_path / '.maaplus/console/devices.json').read_text(encoding='utf-8'))['devices'][0]
        assert stored['last_error'] == first_error['last_error']
        assert stored['last_error_run_id'] == repeated_row['run_id'] != first_error['last_error_run_id']

        svc.enqueue('d1', task='spirit', times=1)
        svc.start_device('d1')
        assert _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'idle')
        device = svc.list_devices()[0]
        assert device['last_error'] == device['worker']['last_error'] == ''
        assert device['last_error_run_id'] == device['last_error_task'] == ''
        failed = next(row for row in svc.get_queue('d1') if row['id'] == failure['id'])
        assert failed['status'] == 'failed'
        assert Path(failed['report_path']).is_file()
    finally:
        release_solo.set()
        svc.close()


def test_log_ring_buffer_isolation_trace_forwarding_and_nonblocking_ws(tmp_path):
    broadcaster = EventBroadcaster()
    store = DeviceLogStore(broadcaster, max_entries=5)
    trace = ConsoleTraceSession(
        tmp_path / '.maaplus/runs',
        device_id='dev-a',
        log_store=store,
        task_name='单人御魂',
    )
    try:
        # Bounded ring buffer keeps latest 5 entries
        for i in range(8):
            store.append('dev-a', message=f'line-{i}')
        store.append('dev-b', message='other-device')

        a_entries = store.query('dev-a', limit=20)
        assert [e['message'] for e in a_entries] == ['line-3', 'line-4', 'line-5', 'line-6', 'line-7']
        assert all(e['device_id'] == 'dev-a' for e in a_entries)

        # TraceSession forwards task.* and guard.* cleanly
        trace.write('task.tick', task='单人御魂', result='CONTINUE')
        trace.write('guard.handled', task='单人御魂', guard='悬赏协作')
        trace.write('other.internal', foo='ignored')
        latest = store.query('dev-a', limit=10)
        assert any(e['event'] == 'task.started' and e['message'] == '开始任务' for e in latest)
        assert any(e['event'] == 'guard.handled' and '悬赏协作' in e['message'] for e in latest)
        assert not any(e['event'] == 'other.internal' for e in latest)
        assert all(e['run_id'] == trace.run_id for e in latest if e['kind'] == 'step')

        # Non-blocking queue drops oldest without stalling worker threads
        async def _verify_nonblocking():
            broadcaster.attach_loop(asyncio.get_running_loop())
            cid, q = broadcaster.subscribe(device_id='dev-a', maxsize=2)
            for idx in range(5):
                broadcaster.publish({'type': 'log', 'device_id': 'dev-a', 'seq': idx})
            await asyncio.sleep(0.02)
            assert q.get_nowait()['type'] == 'resync_required'
            assert q.get_nowait()['seq'] == 4
            broadcaster.unsubscribe(cid)

        asyncio.run(_verify_nonblocking())
    finally:
        trace.close()


def test_concurrent_multi_device_workers_and_safe_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[device]\nserial = "127.0.0.1:16384"\npackage = "com.netease.onmyoji"\n[guards]\nauto_login = false\nrestart_on_disconnect = false\n',
        encoding='utf-8',
    )

    both_running = threading.Barrier(2, timeout=3.0)
    yys_logger = logging.getLogger('yys.multi')

    def app_builder(*, device, settings, debug_images, trace):
        return App.from_runtime(_FakeRuntime(trace=trace), trace=trace)

    def fake_register_tasks(app, settings, overrides=None):
        def solo_tick(tick):
            yys_logger.warning('device warning on %s', settings.device.serial)
            if overrides['solo']['times'] == 1:
                both_running.wait()
            else:
                assert overrides['solo']['times'] == 10
            return TaskResult.DONE

        return {
            'solo': (app.task('solo', solo_tick), SimpleNamespace(completed=1, result=None)),
        }

    monkeypatch.setattr(worker_mod, 'register_tasks', fake_register_tasks)

    svc = ConsoleService(
        workspace_dir=tmp_path,
        app_builder=app_builder,
        start_scheduler=False,
        discovery_runner=lambda *a, **kw: None,
    )
    try:
        svc.add_device({'id': 'devA', 'name': 'A', 'serial': '127.0.0.1:16384', 'identity': 'HW_A'})
        svc.add_device({'id': 'devB', 'name': 'B', 'serial': '127.0.0.1:16416', 'identity': 'HW_B'})
        svc.enqueue('devA', task='solo', times=1)
        svc.enqueue('devB', task='solo', times=1)

        started = svc.start_all()
        assert set(started) == {'devA', 'devB'}
        assert _wait_until(
            lambda: svc.pool.get('devA').status_snapshot()['state'] == 'idle'
            and svc.pool.get('devB').status_snapshot()['state'] == 'idle'
        )
        queues = {key: svc.get_queue(key) for key in ('devA', 'devB')}
        assert queues['devA'][0]['status'] == 'done', queues
        assert queues['devB'][0]['status'] == 'done', queues

        run_a, run_b = (queues[device][0]['run_id'] for device in ('devA', 'devB'))
        assert run_a and run_b and run_a != run_b
        assert svc.query_logs('devA', run_id=run_b) == []
        logs_a = [e['message'] for e in svc.query_logs('devA', run_id=run_a)]
        logs_b = [e['message'] for e in svc.query_logs('devB', run_id=run_b)]
        assert any('16384' in m for m in logs_a)
        assert not any('16416' in m for m in logs_a)
        assert any('16416' in m for m in logs_b)
        assert not any('16384' in m for m in logs_b)

        # Safe mode retains its observer, but no longer rejects targets above three.
        observed = []
        monkeypatch.setattr(worker_mod, 'install_live_observer', lambda app, spec: observed.append(spec.key))
        svc.add_device({'id': 'devSafe', 'name': 'Safe', 'serial': '127.0.0.1:16384', 'identity': 'HW_S', 'safe_mode': True})
        svc.enqueue('devSafe', task='solo', times=10)
        svc.start_device('devSafe')
        assert _wait_until(lambda: svc.pool.get('devSafe').status_snapshot()['state'] == 'idle')
        safe_item = svc.get_queue('devSafe')[0]
        assert safe_item['status'] == 'done', safe_item
        assert observed == ['solo']
    finally:
        svc.close()
