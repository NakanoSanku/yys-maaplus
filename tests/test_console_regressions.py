"""Persistence, scheduling and bounded delivery regressions."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from yys.console.api import create_app
from yys.console.history import append_queue_history, load_queue_history
from yys.console.logs import EventBroadcaster, DeviceLogStore, log_context, ensure_log_capture_installed
from yys.console.models import ScheduleRule, write_json
from yys.console.scheduler import compute_next_run, read_foster_state
from yys.console.service import ConsoleService
from yys.console.paths import initialize_device_state
from yys.persistence import Journal, FosterDeadline, journal_scope
from yys.persistence import RefreshCooldown


def service_at(tmp_path, **kwargs):
    return ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None, **kwargs)


def test_claim_is_durable_atomic_and_not_shared_with_worker(tmp_path):
    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        entry = svc.enqueue('d1', task='solo', times=1)
        claimed = svc._pop_next_pending('d1')
        assert claimed.id == entry['id']
        assert svc._pop_next_pending('d1') is None
        claimed.completed = 99
        assert svc.get_queue('d1')[0]['completed'] == 0
        with pytest.raises(ValueError):
            svc.remove_queue_item('d1', entry['id'])
        svc.clear_queue('d1')
        assert len(svc.get_queue('d1')) == 1
    finally:
        svc.close()
    restarted = service_at(tmp_path)
    try:
        assert restarted.get_queue('d1')[0]['error'] == 'interrupted'
        assert restarted._pop_next_pending('d1') is None
    finally:
        restarted.close()


def test_simultaneous_history_results_are_not_lost(tmp_path):
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda i: append_queue_history(tmp_path, {'id': str(i)}), range(40)))
    assert {entry['id'] for entry in load_queue_history(tmp_path)} == {str(i) for i in range(40)}


def test_journals_are_per_identity_preserving_existing_intents(tmp_path):
    write_json(tmp_path / '.maaplus/state/purchases.json', {'intent': 'unknown'})
    a = initialize_device_state(tmp_path, 'A')
    b = initialize_device_state(tmp_path, 'B')
    assert a != b
    with journal_scope(a):
        assert Journal('purchases').read() == {'intent': 'unknown'}
        Journal('daily').write({'device': 'A'})
        assert FosterDeadline().path.parent == a
        assert RefreshCooldown().path.parent == a
    with journal_scope(b):
        assert Journal('daily').read() == {}
        Journal('daily').write({'device': 'B'})
    assert Journal('daily', root=a).read() == {'device': 'A'}
    assert initialize_device_state(tmp_path, 'A') == a


def test_thread_ingress_is_bounded_and_schedules_only_one_loop_callback():
    callbacks = []
    loop = SimpleNamespace(is_closed=lambda: False, call_soon_threadsafe=lambda fn: callbacks.append(fn))
    broadcaster = EventBroadcaster()
    broadcaster.attach_loop(loop)
    _id, queue = broadcaster.subscribe(maxsize=4)
    with ThreadPoolExecutor(max_workers=1) as executor:
        executor.submit(lambda: [broadcaster.publish({'type': 'log', 'seq': i}) for i in range(10000)]).result()
    assert len(callbacks) == 1
    assert len(broadcaster._pending) == 2000
    callbacks.pop()()
    assert queue.qsize() <= 4
    assert any(queue.get_nowait()['type'] == 'resync_required' for _ in range(queue.qsize()))


def test_exception_logs_keep_traceback_and_task_filter():
    ensure_log_capture_installed()
    store = DeviceLogStore(EventBroadcaster())
    with log_context(device_id='d1', task_name='solo', store=store):
        try:
            raise ValueError('original failure')
        except ValueError:
            logging.getLogger('yys.review').exception('tick failed')
    entries = store.query('d1', task='solo')
    assert len(entries) == 1
    assert 'ValueError: original failure' in entries[0]['message']
    assert store.query('d1', task='other') == []


def test_global_websocket_replays_every_buffered_line_and_queue_after_disconnect(tmp_path):
    svc = service_at(tmp_path)
    svc.add_device({'id': 'd1', 'serial': 'fake'})
    try:
        with TestClient(create_app(svc)) as client:
            with client.websocket_connect('/api/ws') as ws:
                assert ws.receive_json()['type'] == 'snapshot'
                assert ws.receive_json()['entries'] == []
            for i in range(900):
                svc.log_store.append('d1', task='solo', message=str(i))
            svc.enqueue('d1', task='solo', times=1)
            with client.websocket_connect('/api/ws') as ws:
                snapshot = ws.receive_json()
                assert len(snapshot['queues']['d1']) == 1
                backlog = ws.receive_json()
                assert backlog['replace'] is True
                assert [e['message'] for e in backlog['entries']] == [str(i) for i in range(900)]
                svc.update_device('d1', {'name': 'changed'})
                assert ws.receive_json() == {'type': 'devices_updated'}
    finally:
        svc.close()


@pytest.mark.parametrize('weekdays', [[], [-1], [7]])
def test_empty_or_invalid_weekdays_never_mean_every_day(weekdays):
    rule = ScheduleRule('r1', 'Daily', 'd1', weekdays=weekdays)
    with pytest.raises(ValueError):
        compute_next_run(rule, datetime.now(timezone.utc))


def test_missed_notifications_survive_second_restart_until_cleared(tmp_path):
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    write_json(tmp_path / '.maaplus/console/schedules.json', {'rules': [
        ScheduleRule('once', 'old', 'd1', kind='once', run_at='2026-01-01T00:00:00+00:00',
                     next_run_at='2026-01-01T00:00:00+00:00').to_dict()]})
    for _ in range(2):
        svc = service_at(tmp_path, clock=lambda: now)
        assert len(svc.list_schedules()['missed']) == 1
        assert svc.scheduler.tick() == []
        svc.close()
    svc = service_at(tmp_path, clock=lambda: now)
    svc.clear_missed_schedules()
    svc.close()
    svc = service_at(tmp_path, clock=lambda: now)
    assert svc.list_schedules()['missed'] == []
    svc.close()


@pytest.mark.parametrize('due', ['invalid', float('inf'), -1, 10**30, None])
def test_corrupt_foster_deadline_cannot_break_schedules(tmp_path, due):
    write_json(tmp_path / '.maaplus/state/foster.json', {'next_due': due, 'reason': '寄养'})
    assert read_foster_state(tmp_path)['next_due_at'] == ''


def test_foster_utf8_and_device_timer_precedence(tmp_path):
    due = datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp()
    write_json(tmp_path / '.maaplus/state/foster.json', {'next_due': due, 'reason': '已寄养'})
    assert read_foster_state(tmp_path)['reason'] == '已寄养'
    device_root = initialize_device_state(tmp_path, 'A')
    write_json(device_root / 'foster.json', {'next_due': due + 3600, 'reason': '独立设备'})
    assert read_foster_state(tmp_path, state_root=device_root)['next_due_epoch'] == due + 3600


def test_late_worker_updates_cannot_rewind_finished_or_retried_items(tmp_path):
    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        svc.enqueue('d1', task='solo', times=1)
        first = svc._pop_next_pending('d1')
        stale = type(first).from_dict(first.to_dict())
        first.status = 'failed'
        svc._handle_item_finished('d1', first)
        svc._handle_item_updated('d1', stale)
        assert svc.get_queue('d1')[0]['status'] == 'failed'
        svc.retry_queue_item('d1', first.id)
        second = svc._pop_next_pending('d1')
        assert second.attempt_id != first.attempt_id
        svc._handle_item_updated('d1', stale)
        assert svc.get_queue('d1')[0]['attempt_id'] == second.attempt_id
        second.status = 'done'
        svc._handle_item_finished('d1', second)
        history = load_queue_history(tmp_path)
        assert len(history) == 2
        assert history[0]['id'] != history[1]['id']
    finally:
        svc.close()


def test_enabling_expired_foster_timer_reports_missed_without_running(tmp_path):
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    write_json(tmp_path / '.maaplus/state/foster.json', {'next_due': now.timestamp() - 3600})
    svc = service_at(tmp_path, clock=lambda: now)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        svc.update_foster_schedule(auto_refoster=True, device_id='d1', auto_start=False)
        assert svc.list_schedules()['missed'][0]['kind'] == 'foster'
        assert svc.scheduler.tick() == []
        assert svc.get_queue('d1') == []
    finally:
        svc.close()


def test_foster_deadline_not_replayed_when_local_utc_offset_changes(tmp_path):
    now = [datetime(2026, 1, 2, tzinfo=timezone.utc)]
    due = now[0] + timedelta(minutes=1)
    write_json(tmp_path / '.maaplus/state/foster.json', {'next_due': due.timestamp()})
    svc = service_at(tmp_path, clock=lambda: now[0])
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        svc.update_foster_schedule(auto_refoster=True, device_id='d1', auto_start=False)
        assert svc.list_devices()[0]['next_schedule_at']
        now[0] = due
        assert svc.scheduler.tick() == ['foster']
        now[0] = due.astimezone(timezone(timedelta(hours=8)))
        assert svc.scheduler.tick() == []
        assert len(svc.get_queue('d1')) == 1
    finally:
        svc.close()


def test_default_scheduler_uses_system_calendar_not_todays_fixed_offset(tmp_path, monkeypatch):
    from yys.console import scheduler
    seen = []
    original = scheduler._resolve_wall_time
    def resolve(day, wall_time, tz):
        seen.append(tz)
        return original(day, wall_time, tz)
    monkeypatch.setattr(scheduler, '_resolve_wall_time', resolve)
    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        svc.upsert_schedule({'device_id': 'd1', 'target_key': 'solo', 'kind': 'daily'})
        assert seen and all(tz == 'local' for tz in seen)
    finally:
        svc.close()


def test_global_skip_and_invalid_presets_and_schedules(tmp_path):
    svc = service_at(tmp_path)
    try:
        for device_id in ('d1', 'd2'):
            svc.add_device({'id': device_id, 'serial': device_id})
            svc.enqueue(device_id, task='solo', times=1)
            svc.enqueue(device_id, task='spirit', times=1)
        with TestClient(create_app(svc)) as client:
            result = client.post('/api/global/skip')
            assert result.status_code == 200
            assert len(result.json()['results']) == 2
        assert [item['status'] for item in svc.get_queue('d1')] == ['skipped', 'pending']
        assert [item['status'] for item in svc.get_queue('d2')] == ['skipped', 'pending']
        for times in (-1, 0, 1.5, True):
            with pytest.raises(ValueError):
                svc.save_preset('bad', [{'task': 'solo', 'times': times}])
        for change in ({'interval_minutes': 0}, {'enabled': 'false'}, {'times': -1}):
            with pytest.raises(ValueError):
                svc.upsert_schedule({'device_id': 'd1', 'kind': 'interval', 'target_key': 'solo', **change})
    finally:
        svc.close()


def test_concurrent_form_saves_merge_without_losing_changes(tmp_path):
    svc = service_at(tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(svc.save_config, patch={section: {'times': count}}, confirmed=True)
                       for section, count in [('solo', 2), ('awakening', 3)]]
            assert all(future.result()['saved'] for future in futures)
        settings = svc.get_config()['settings']
        assert settings['solo']['times'] == 2
        assert settings['awakening']['times'] == 3
    finally:
        svc.close()


def test_history_understands_real_maaplus_done_tick(tmp_path):
    from yys.console.history import scan_run_history
    path = tmp_path / '.maaplus/runs/real/run.jsonl'
    path.parent.mkdir(parents=True)
    path.write_text('{"event":"task.tick","result":"DONE","task":"solo","timestamp":"2026-01-01T00:00:00+00:00"}\n', encoding='utf-8')
    record = scan_run_history(tmp_path)[0]
    assert record['outcome'] == 'done'
    assert record['timestamp'] == '2026-01-01T00:00:00+00:00'
