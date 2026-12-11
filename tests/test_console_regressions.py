"""Persistence, scheduling and bounded delivery regressions."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import logging
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from yys.console.api import create_app
from yys.console.auth import LanAuthManager
from yys.console.history import append_queue_history, load_queue_history
from yys.console.logs import EventBroadcaster, DeviceLogStore, log_context, ensure_log_capture_installed
from yys.console.models import ScheduleRule, read_json, write_json
from yys.console.scheduler import compute_next_run
from yys.console.service import ConsoleService
from yys.persistence import Journal, FosterDeadline, device_state_root, initialize_device_state, journal_scope
from yys.persistence import migrate_legacy_state
from yys.persistence import RefreshCooldown


def service_at(tmp_path, **kwargs):
    return ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None, **kwargs)


def test_claim_is_durable_atomic_and_not_shared_with_worker(tmp_path, monkeypatch):
    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        entry = svc.enqueue('d1', task='barrier_card', options={'card_types': ['太鼓', '斗鱼']})
        events = []
        monkeypatch.setattr(svc.broadcaster, 'publish', events.append)
        claimed = svc._pop_next_pending('d1')
        assert claimed.id == entry['id']
        assert svc._pop_next_pending('d1') is None
        claim, = events
        assert claim['type'] == 'queue_updated'
        claimed.completed = 99
        claimed.options['card_types'].reverse()
        saved, = svc.get_queue('d1')
        assert saved['completed'] == 0
        assert saved['options']['card_types'] == ['太鼓', '斗鱼']
        assert claim['items'] == [saved]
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


def test_queue_snapshot_keeps_nested_payloads_independent():
    from dataclasses import asdict, dataclass
    from yys.console.models import QueueItem

    @dataclass
    class RunCounts:
        victories: list[int]

    item = QueueItem('q1', 'barrier_card', options={'card_types': ['太鼓', '斗鱼']},
                     result={'details': RunCounts([4])}, confirmed_challenge={'difficulty': 3})
    snapshot = item.to_dict()
    assert snapshot == asdict(item)
    snapshot['options']['card_types'].reverse()
    snapshot['result']['details']['victories'].append(5)
    snapshot['confirmed_challenge']['difficulty'] = 9
    assert item.options == {'card_types': ['太鼓', '斗鱼']}
    assert item.result['details'] == RunCounts([4])
    assert item.confirmed_challenge == {'difficulty': 3}
    item.runtime_note = 'transient'
    assert item.to_dict() == asdict(item)

    pending = QueueItem('q2', 'mail')
    pending.to_dict()['options']['transient'] = True
    assert pending.options == {}


@pytest.mark.parametrize('replace_snapshot', [False, True])
def test_restarts_recover_progress_for_the_current_snapshot(tmp_path, replace_snapshot):
    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        svc.enqueue('d1', task='awakening', times=15, options={'difficulty': 0})
        item = svc._pop_next_pending('d1')
        item.run_id = 'active-run'
        svc._handle_item_updated('d1', item)
        original = svc._queues_path.read_bytes()

        item.completed, item.progress_target = 4, 15
        confirmed = {'kirin': '水麒麟', 'difficulty': 3}
        item.confirmed_challenge = confirmed
        parameters = {'times': 15, 'options': {'kirin': '水麒麟', 'difficulty': 0, 'team_preset': '日常/觉醒'}}
        item.run_parameters = parameters
        svc._handle_item_updated('d1', item, progress_in_state=True)
        assert svc._queues_path.read_bytes() == original
        checkpoint = svc._queue_progress_path.read_bytes()
        assert svc.get_queue('d1')[0]['completed'] == 4

        if replace_snapshot:
            item.status, item.completed = 'paused', 5
            svc._handle_item_updated('d1', item)
            assert svc._queue_progress_path.read_bytes() == checkpoint
    finally:
        svc.close()

    restarted = service_at(tmp_path)
    try:
        saved, = restarted.get_queue('d1')
        assert saved['error'] == 'interrupted'
        assert saved['run_id'] == 'active-run'
        assert saved['completed'] == (5 if replace_snapshot else 4)
        assert saved['progress_target'] == 15
        assert saved['confirmed_challenge'] == confirmed
        assert saved['run_parameters'] == parameters
        assert saved['options'] == {'difficulty': 0}
        history_item, = load_queue_history(tmp_path)
        assert history_item['completed'] == saved['completed']
        assert history_item['confirmed_challenge'] == confirmed
        assert history_item['run_parameters'] == parameters
        pending, = restarted.retry_queue_item('d1', saved['id'])
        assert pending['status'] == 'pending' and pending['confirmed_challenge'] is None
        assert pending['run_parameters'] is None
        claimed = restarted._pop_next_pending('d1')
        assert claimed.confirmed_challenge is None and claimed.run_parameters is None
        assert load_queue_history(tmp_path)[0]['confirmed_challenge'] == confirmed
    finally:
        restarted.close()


def test_simultaneous_history_results_are_not_lost(tmp_path):
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda i: append_queue_history(tmp_path, {'id': str(i)}), range(40)))
    assert {entry['id'] for entry in load_queue_history(tmp_path)} == {str(i) for i in range(40)}


def test_finished_task_without_push_writes_the_queue_once_and_replays_history(tmp_path, monkeypatch):
    from yys.console import history, service

    writes = []

    def track_write(path, payload, **kwargs):
        writes.append(path.name)
        write_json(path, payload, **kwargs)

    monkeypatch.setattr(service, 'write_json', track_write)
    monkeypatch.setattr(history, 'write_json', track_write)
    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        svc.enqueue('d1', task='mail')
        item = svc._pop_next_pending('d1')
        item.status = 'done'
        writes.clear()

        svc._handle_item_finished('d1', item)

        assert writes == ['queues.json']
        assert (tmp_path / '.maaplus/console/history.db').is_file()
        saved, = load_queue_history(tmp_path)
        assert saved['id'] == f'{item.id}-{item.attempt_id}'
    finally:
        svc.close()

    checkpoint = json.loads(svc._queues_path.read_text(encoding='utf-8'))
    assert checkpoint['completions'][saved['id']]['history_pending']
    checkpoint['completions'][saved['id']]['codex_pending'] = True
    write_json(svc._queues_path, checkpoint)
    writes.clear()
    reopened = service_at(tmp_path)
    try:
        assert load_queue_history(tmp_path) == [saved]
        assert reopened.get_queue('d1')[0]['status'] == 'done'
        assert not reopened._completions
        assert writes == []
    finally:
        reopened.close()


def test_completed_history_recovers_after_write_failure_and_queue_clear(tmp_path, monkeypatch):
    from yys.console import service

    def fail(*args, **kwargs):
        raise OSError('history locked')

    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake'})
        svc.enqueue('d1', task='mail')
        item = svc._pop_next_pending('d1')
        item.status = 'done'
        with monkeypatch.context() as io:
            io.setattr(service, 'append_queue_history', fail)
            svc._handle_item_finished('d1', item)
            svc.scheduler.tick()
        assert svc.get_queue('d1')[0]['status'] == 'done'
        assert load_queue_history(tmp_path) == []
        assert len(svc.query_logs('d1', search='历史写入失败')) == 1
        svc.clear_queue('d1', only_finished=True)
    finally:
        svc.close()

    restarted = service_at(tmp_path)
    try:
        restarted.scheduler.tick()
        assert restarted.get_queue('d1') == []
        saved, = load_queue_history(tmp_path)
        assert saved['id'] == f'{item.id}-{item.attempt_id}'
        assert saved['status'] == 'done'
    finally:
        restarted.close()


@pytest.mark.parametrize('key_steps', [True, False])
def test_archived_run_logs_are_readable_after_restart_and_scoped_to_the_owner(tmp_path, key_steps):
    run_id = 'a' * 32
    svc = service_at(tmp_path)
    try:
        svc.add_device({'id': 'own', 'serial': 'fixture-own'})
        svc.add_device({'id': 'other', 'serial': 'fixture-other'})
        svc.enqueue('own', task='mail')
        item = svc._pop_next_pending('own')
        item.run_id, item.status = run_id, 'failed'
        svc._handle_item_finished('own', item)
        svc.clear_queue('own', only_finished=True)
    finally:
        svc.close()

    trace = tmp_path / '.maaplus/runs' / run_id / 'run.jsonl'
    trace.parent.mkdir(parents=True)
    report = trace.parent / 'failures' / '20261118T080000000000Z-领取邮箱'
    latest = report / 'images' / 'frame-2-last-frame-a.png'
    last_input = report / 'images' / 'frame-1-last-input-last-hit-b.png'
    latest.parent.mkdir(parents=True)
    latest.write_bytes(b'latest screenshot')
    last_input.write_bytes(b'last input')
    write_json(report / 'summary.json', {
        'run_id': run_id, 'debug_paths': [str(latest), 'expired.png', str(last_input), 'summary.md'],
    })
    fields = {'timestamp': '2026-11-18T08:00:00Z', 'task': '领取邮箱'}
    raw_start = {**fields, 'event': 'task.started'}
    raw_end = {**fields, 'event': 'task.failed', 'reason': '收件完成画面未出现',
               'report_path': str(report / 'summary.md')}
    records = [raw_start, raw_end]
    if key_steps:
        records += [
            {**raw_start, 'key_log': True, 'message': '开始任务', 'level': 'INFO'},
            {**raw_end, 'key_log': True, 'message': '失败 · 收件完成画面未出现', 'level': 'ERROR'},
        ]
    trace.write_text('\n'.join(json.dumps(record, ensure_ascii=False) for record in records), encoding='utf-8')

    reopened = service_at(tmp_path)
    try:
        with TestClient(create_app(reopened), client=('127.0.0.1', 1234)) as client:
            path = '/api/devices/own/logs'
            assert client.get(path, params={'run_id': run_id}).json() == {'entries': []}
            scope = {'run_id': run_id, 'archive': 'true'}
            start, failure = client.get(path, params=scope).json()['entries']
            assert [start['event'], failure['event']] == ['task.started', 'task.failed']
            assert failure['run_id'] == run_id and failure['device_id'] == 'own'
            assert failure['level'] == 'ERROR' and '收件完成画面未出现' in failure['message']
            filters = {**scope, 'level': 'error', 'task': '领取邮箱', 'search': '收件完成'}
            assert client.get(path, params={**filters, 'after_seq': start['seq']}).json()['entries'] == [failure]
            assert failure['message'] in client.get(f'{path}/download', params=filters).text
            assert client.get('/api/devices/other/logs', params=scope).json() == {'entries': []}
            image_params = {'run_id': run_id, 'report_id': report.name}
            image = client.get(f'{path}/failure-image', params=image_params)
            assert image.status_code == 200 and image.content == latest.read_bytes()
            assert image.headers['content-type'] == 'image/png' and image.headers['cache-control'] == 'no-store'
            gallery = client.get(f'{path}/failure-images', params=image_params)
            assert gallery.headers['cache-control'] == 'no-store'
            assert gallery.json() == {'images': [
                {'index': 0, 'roles': ['last-frame']}, {'index': 2, 'roles': ['last-input', 'last-hit']},
            ]}
            requested = {**image_params, 'image_index': 2}
            assert client.get(f'{path}/failure-image', params=requested).content == last_input.read_bytes()
            assert client.get(f'{path}/failure-image', params={**image_params, 'image_index': 1}).status_code == 404
            assert client.get(f'{path}/failure-image', params={**image_params, 'image_index': 999}).status_code == 404
            assert client.get('/api/devices/other/logs/failure-image', params=image_params).status_code == 404
            assert client.get('/api/devices/other/logs/failure-image', params=requested).status_code == 404
            assert client.get('/api/devices/other/logs/failure-images', params=image_params).json() == {'images': []}
            assert client.get(f'{path}/failure-image', params={**image_params, 'report_id': '..'}).status_code == 404
            auth = LanAuthManager(lan=True)
            phone_app = create_app(reopened, lan=True, lan_ips=['192.0.2.1'], auth_manager=auth)
            with TestClient(phone_app, base_url='http://127.0.0.1', client=('192.0.2.1', 1234)) as phone:
                assert phone.get(f'{path}/failure-image', params=image_params).status_code == 401
                assert phone.get(f'{path}/failure-images', params=image_params).status_code == 401
                assert phone.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
                assert phone.get(f'{path}/failure-image', params=image_params).content == latest.read_bytes()
                assert phone.get(f'{path}/failure-images', params=image_params).json() == gallery.json()
            latest.unlink()
            assert client.get(f'{path}/failure-image', params=image_params).content == last_input.read_bytes()
            assert client.get(f'{path}/failure-images', params=image_params).json() == {'images': gallery.json()['images'][1:]}
            last_input.unlink()
            assert client.get(f'{path}/failure-image', params=image_params).status_code == 404
    finally:
        reopened.close()


def test_renamed_task_finds_older_cli_history(tmp_path):
    from yys.console.history import scan_run_history

    trace = tmp_path / '.maaplus/runs/old-mail/run.jsonl'
    trace.parent.mkdir(parents=True)
    trace.write_text('\n'.join(json.dumps({'task': '领取邮箱', 'event': event})
                              for event in ('task.started', 'task.done')), encoding='utf-8')
    for name in ('mail', '领取邮箱', '一键领取邮箱奖励'):
        row, = scan_run_history(tmp_path, task=name)
        assert row['run_id'] == 'old-mail' and row['task_name'] == '领取邮箱'


def test_legacy_queue_and_verbose_history_resolve_skips_from_handler_results(tmp_path):
    from yys.console.history import scan_run_history
    from yys.console.models import QueueItem
    reason = 'no illustration reward overlay'
    skipped = {'status': 'skipped', 'reason': reason}
    old = {'id': 'automatic', 'task': 'illustration', 'status': 'done', 'result': skipped, 'codex': {'status': 'queued'}}
    manual = {**old, 'id': 'manual', 'status': 'skipped', 'error': 'skipped by user'}
    plan = {**old, 'id': 'plan', 'task': 'daily', 'result': {'results': {'illustration': skipped}}}
    assert [QueueItem.from_dict(raw).status for raw in (old, manual, plan)] == ['skipped', 'skipped', 'done']
    for raw in (old, manual, plan):
        append_queue_history(tmp_path, raw)
    folder = tmp_path / '.maaplus/runs/raw-cli'
    folder.mkdir(parents=True)
    events = [{'event': 'task.started'}, {'event': 'task.skipped', 'key_log': True, 'reason': reason},
              {'event': 'task.tick', 'result': 'DONE'}]
    (folder / 'run.jsonl').write_text('\n'.join(json.dumps(dict(e, task='插画')) for e in events), encoding='utf-8')
    rows = {h['id']: (h['outcome'], h['reason']) for h in scan_run_history(tmp_path)}
    assert rows == {'automatic': ('skipped', reason), 'manual': ('skipped', 'skipped by user'),
                    'plan': ('done', ''), 'run-raw-cli': ('skipped', reason)}


def test_journals_are_per_identity_preserving_existing_intents(tmp_path):
    write_json(tmp_path / '.maaplus/state/purchases.json', {'intent': 'unknown'})
    a = initialize_device_state(tmp_path, 'A')
    b = initialize_device_state(tmp_path, 'B')
    assert a != b
    assert Journal('purchases', b).read() == Journal('purchases', a).read() == {}
    assert migrate_legacy_state(tmp_path, 'A') == a
    with journal_scope(a):
        assert Journal('purchases').read() == {'intent': 'unknown'}
        Journal('daily').write({'device': 'A'})
        assert FosterDeadline().path.parent == a
        assert RefreshCooldown().path.parent == a
    with journal_scope(b):
        assert Journal('daily').read() == {}
        assert Journal('purchases').read() == {}
        Journal('daily').write({'device': 'B'})
    assert Journal('daily', root=a).read() == {'device': 'A'}
    assert initialize_device_state(tmp_path, 'A') == a
    assert migrate_legacy_state(tmp_path, 'A') == a
    with pytest.raises(ValueError, match='另一台设备'):
        migrate_legacy_state(tmp_path, 'B')
    assert Journal('purchases', root=tmp_path / '.maaplus/state').read() == {'intent': 'unknown'}


def test_cli_and_console_share_canonical_state_after_adb_connect(tmp_path, monkeypatch):
    from contextlib import contextmanager
    from yys import bootstrap
    from yys.settings import Settings

    connected = False

    @contextmanager
    def build(*args, **kwargs):
        nonlocal connected
        connected = True
        yield object()

    def adb(*args, **kwargs):
        return SimpleNamespace(returncode=0, stdout='HW' if connected else '')

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, '_create_app', build)
    monkeypatch.setattr(bootstrap.subprocess, 'run', adb)
    svc = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=adb)
    try:
        svc.add_device({'id': 'd1', 'serial': 'alias-b'})
        with bootstrap.create_app(Settings(), serial='alias-a', workspace_dir=tmp_path):
            FosterDeadline().save(200, 'placed')
        svc._resolve_worker_identity(svc._ensure_device('d1'))
        assert read_json(svc._device_state_root('d1') / 'foster.json', {})['next_due'] == 200
        assert not (device_state_root(tmp_path, 'alias-a') / 'foster.json').exists()
        assert not (tmp_path / '.maaplus/state/foster.json').exists()
    finally:
        svc.close()


def test_migration_resumes_after_partial_write_and_keeps_other_devices_separate(tmp_path, monkeypatch):
    legacy = tmp_path / '.maaplus/state'
    Journal('daily', legacy).write({'mail': 'done'})
    Journal('purchases', legacy).write({'intent': 'unknown'})
    target = device_state_root(tmp_path, 'A')
    write = Journal.write

    def fail_purchase_copy(journal, value):
        if journal.path == target / 'purchases.json':
            raise OSError('locked file')
        write(journal, value)

    with monkeypatch.context() as io:
        io.setattr(Journal, 'write', fail_purchase_copy)
        with pytest.raises(OSError, match='locked file'):
            migrate_legacy_state(tmp_path, 'A')
    assert Journal('daily', target).read() == {'mail': 'done'}
    with pytest.raises(RuntimeError, match='迁移尚未完成'):
        initialize_device_state(tmp_path, 'A')
    assert Journal('daily', initialize_device_state(tmp_path, 'B')).read() == {}
    assert migrate_legacy_state(tmp_path, 'A') == initialize_device_state(tmp_path, 'A') == target
    assert Journal('purchases', target).read() == {'intent': 'unknown'}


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
    assert 'Traceback' in entries[0]['fields']['traceback']
    assert 'Traceback' not in entries[0]['message']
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
