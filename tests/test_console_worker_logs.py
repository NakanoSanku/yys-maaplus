"""Worker lifecycle, cooperative pausing/stopping/skipping, screenshot lock, and log WS tests."""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
import threading
import time
from types import SimpleNamespace

from maaplus import App, TaskResult, TaskStatus
import numpy as np
import pytest

from yys import bootstrap
from yys.console import worker as worker_mod
from yys.console.logs import ConsoleTraceSession, DeviceLogStore, EventBroadcaster, log_context
from yys.console.models import write_json
from yys.console.service import ConsoleService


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


def test_worker_pausing_paused_stop_skip_and_screenshot_sync(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[device]\nserial = "127.0.0.1:16384"\npackage = "com.netease.onmyoji"\n[guards]\nauto_login = false\nrestart_on_disconnect = false\n',
        encoding='utf-8',
    )

    entered_tick = threading.Event()
    release_tick = threading.Event()
    yys_logger = logging.getLogger('yys.test_worker')

    def app_builder(*, device, settings, debug_images, trace):
        rt = _FakeRuntime(trace=trace)
        return App.from_runtime(rt, trace=trace)

    handlers: dict[str, SimpleNamespace] = {}

    def fake_register_tasks(app, settings, overrides=None):
        result_map = {}

        def make_pair(key, total_ticks):
            handler = SimpleNamespace(completed=0, result=None)
            handlers[key] = handler

            def on_tick(tick):
                yys_logger.info('running tick for %s step=%s', key, handler.completed + 1)
                if key == 'solo' and handler.completed == 0:
                    entered_tick.set()
                    release_tick.wait(timeout=3.0)
                handler.completed += 1
                if handler.completed >= total_ticks:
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
        svc.enqueue(dev['id'], task='solo', times=2)
        svc.enqueue(dev['id'], task='awakening', times=2)

        svc.start_device(dev['id'])
        assert entered_tick.wait(timeout=3.0), (
            f"queue={svc.get_queue(dev['id'])}, snap={svc.pool.get(dev['id']).status_snapshot()}"
        )

        # While blocked in tick: screenshot must cleanly skip due to busy tick
        busy_cap = svc.capture_screenshot(dev['id'])
        assert busy_cap['skipped'] is True
        assert busy_cap['reason'] == 'tick_busy'

        # Calling pause mid-tick enters `pausing`, NOT `paused` yet
        snap_pausing = svc.pause_device(dev['id'])
        assert snap_pausing['state'] == 'pausing'

        # Release the tick: worker settles cleanly into `paused`
        release_tick.set()
        assert _wait_until(lambda: svc.pool.get(dev['id']).status_snapshot()['state'] == 'paused')

        # Between ticks while paused: screenshot must capture cleanly via existing controller
        cap = svc.capture_screenshot(dev['id'])
        assert cap['captured'] is True
        assert cap['skipped'] is False
        png, _ts = svc.get_screenshot_png(dev['id'])
        assert png is not None and png.startswith(b'\x89PNG')

        # Resume and wait for queue to finish both items
        svc.resume_device(dev['id'])
        assert _wait_until(lambda: svc.pool.get(dev['id']).status_snapshot()['state'] == 'idle')
        queue = {q['task']: q for q in svc.get_queue(dev['id'])}
        assert queue['solo']['status'] == 'done'
        assert queue['solo']['completed'] == 2
        assert queue['awakening']['status'] == 'done'

        # Verify logs were captured for dev1 with task name
        logs = svc.query_logs(dev['id'], limit=100)
        assert any('running tick for solo' in entry['message'] for entry in logs)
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
        return App.from_runtime(_FakeRuntime(trace=trace), trace=trace)

    def fake_register_tasks(app, settings, overrides=None):
        def solo_tick(tick):
            solo_entered.set()
            release_solo.wait(timeout=2.0)
            return TaskResult.CONTINUE

        def spirit_tick(tick):
            return TaskResult.DONE

        return {
            'solo': (app.task('solo', solo_tick), SimpleNamespace(completed=1, result=None)),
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
        broadcaster=broadcaster,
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
        assert any(e['event'] == 'task.started' and e['message'] == '开始任务「单人御魂」' for e in latest)
        assert any(e['event'] == 'guard.handled' and '悬赏协作' in e['message'] for e in latest)
        assert not any(e['event'] == 'other.internal' for e in latest)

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
            yys_logger.info('multi tick on %s', settings.device.serial)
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

        logs_a = [e['message'] for e in svc.query_logs('devA')]
        logs_b = [e['message'] for e in svc.query_logs('devB')]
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


def test_routine_per_tick_trace_events_do_not_reach_the_live_log():
    # Live 2026-11-14: 412 lines for a one-minute task, almost all guard.checked IGNORE.
    from yys.console.logs import is_routine_trace
    assert is_routine_trace('task.tick', {'task': 'x'})
    assert is_routine_trace('guard.checked', {'guard': 'g', 'decision': 'IGNORE'})
    assert not is_routine_trace('guard.checked', {'guard': 'g', 'decision': 'HANDLED'})
    assert not is_routine_trace('task.started', {'task': 'x'})
    assert not is_routine_trace('task.failed', {'task': 'x'})
