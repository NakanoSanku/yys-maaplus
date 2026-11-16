"""Backend tests for task_info metadata and /api/timeline projection & estimation."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.auth import LanAuthManager
from yys.console.history import append_queue_history
from yys.console.models import QueueItem, ScheduleRule
from yys.console.service import ConsoleService
from yys.console.task_info import TASK_INFO, missing_task_info_keys
from yys.console.timeline import MAX_RULE_OCCURRENCES
from yys.tasks import ALL_TASKS

_SHANGHAI = timezone(timedelta(hours=8))


def _make_service(tmp_path: Path, *, now: datetime | None = None) -> ConsoleService:
    clock = (lambda: now) if now is not None else None
    return ConsoleService(
        workspace_dir=tmp_path,
        clock=clock,
        start_scheduler=False,
        discovery_runner=lambda *a, **kw: None,
    )


def test_task_info_covers_all_catalog_keys(tmp_path):
    assert missing_task_info_keys() == []
    svc = _make_service(tmp_path)
    try:
        tasks = svc.list_tasks()
        assert len(tasks) == len(ALL_TASKS)
        by_key = {item['key']: item for item in tasks}
        for spec in ALL_TASKS:
            item = by_key[spec.key]
            assert item['summary'].strip()
            assert item['stop_when'].strip()
            assert item['start_screen'].strip()
            assert item['notes'].strip()
            assert isinstance(item['verified'], bool)
            assert item['verified'] is TASK_INFO[spec.key].verified

        assert by_key['solo']['verified'] is True
        assert by_key['foster']['verified'] is True
        assert by_key['liudao']['verified'] is True
        assert by_key['liudao_jue']['verified'] is False
        assert by_key['team']['verified'] is False
        assert by_key['share']['verified'] is False
        assert by_key['agency']['verified'] is False
        assert by_key['golden']['verified'] is False
    finally:
        svc.close()


def test_timeline_idle_queue_waiting_start(tmp_path):
    now = datetime(2026, 11, 15, 10, 0, 0, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        dev = svc.add_device({'id': 'dev1', 'name': '主力', 'serial': '127.0.0.1:16384'})
        q1 = svc.enqueue(dev['id'], task='solo', times=3)
        q2 = svc.enqueue(dev['id'], task='foster', times=1)

        tl = svc.get_timeline(device_id='dev1', hours=24)
        assert tl['now'] == now.isoformat(timespec='seconds')
        queue_entries = [e for e in tl['entries'] if e['source'] == 'queue']
        assert [e['queue_item_id'] for e in queue_entries] == [q1['id'], q2['id']]
        for entry in queue_entries:
            assert entry['status'] == 'waiting_start'
            assert entry['note'] == '需要点开始'
        # Chained in queue order from now, not all stacked at the same minute.
        assert queue_entries[0]['expected_start'] == now.isoformat(timespec='seconds')
        assert queue_entries[1]['expected_start'] == queue_entries[0]['expected_end']
        assert queue_entries[1]['expected_start'] > queue_entries[0]['expected_start']
    finally:
        svc.close()


def test_timeline_running_queue_schedule_chaining_and_delay(tmp_path):
    now = datetime(2026, 11, 15, 10, 0, 0, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        dev = svc.add_device({'id': 'dev1', 'name': '主力', 'serial': '127.0.0.1:16384'})
        # Running item started 1 min ago: 4 times total, 1 completed -> 3 remaining * 45s = 135s -> ends 10:02:15
        running_item = QueueItem(
            id='item-run',
            task='solo',
            task_name='单人副本',
            times=4,
            completed=1,
            status='running',
            started_at='2026-11-15T09:59:00+08:00',
        )
        pending_item = QueueItem(
            id='item-next',
            task='awakening',
            task_name='单人觉醒',
            times=2,
            status='pending',
        )
        with svc._lock:
            svc._queues[dev['id']] = [running_item, pending_item]
        worker = svc.pool.get(dev['id'])
        with worker._lock:
            worker._state = 'running'
            worker._current_item = running_item

        # Scheduled task at 10:03:00 (while pending_item ends at 10:02:15 + 90s = 10:03:45) -> delayed!
        svc.upsert_schedule({
            'id': 'sched-delay',
            'name': '整点刷御灵',
            'device_id': dev['id'],
            'kind': 'once',
            'run_at': '2026-11-15T10:03:00+08:00',
            'target_type': 'task',
            'target_key': 'spirit',
            'times': 2,
            'auto_start': True,
            'enabled': True,
        })
        # Scheduled task at 12:00:00 -> not delayed
        svc.upsert_schedule({
            'id': 'sched-clean',
            'name': '中午地鬼',
            'device_id': dev['id'],
            'kind': 'once',
            'run_at': '2026-11-15T12:00:00+08:00',
            'target_type': 'task',
            'target_key': 'digui',
            'times': 3,
            'auto_start': True,
            'enabled': True,
        })

        tl = svc.get_timeline(device_id=dev['id'], hours=24)
        entries = tl['entries']
        assert [e['source'] for e in entries] == ['running', 'queue', 'schedule', 'schedule']

        run_e, q_e, delayed_e, clean_e = entries
        assert run_e['completed'] == 1 and run_e['times'] == 4
        assert run_e['expected_start'] == '2026-11-15T09:59:00+08:00'
        assert run_e['expected_end'] == '2026-11-15T10:02:15+08:00'

        assert q_e['expected_start'] == '2026-11-15T10:02:15+08:00'
        assert q_e['expected_end'] == '2026-11-15T10:03:45+08:00'
        assert q_e['note'] == ''

        assert delayed_e['planned_at'] == '2026-11-15T10:03:00+08:00'
        assert delayed_e['expected_start'] == '2026-11-15T10:03:45+08:00'
        assert delayed_e['note'] == '前面任务未完成，会顺延'

        assert clean_e['planned_at'] == '2026-11-15T12:00:00+08:00'
        assert clean_e['expected_start'] == '2026-11-15T12:00:00+08:00'
        assert clean_e['note'] == ''
    finally:
        svc.close()


def test_timeline_schedule_cap_and_preset_expansion(tmp_path):
    now = datetime(2026, 11, 15, 10, 0, 0, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        dev = svc.add_device({'id': 'dev1', 'name': '主力', 'serial': '127.0.0.1:16384'})
        preset = svc.save_preset('每日两件套', [{'task': 'daily', 'times': 1}, {'task': 'foster', 'times': 1}])

        svc.upsert_schedule({
            'id': 'sched-fast',
            'name': '高频测试',
            'device_id': dev['id'],
            'kind': 'interval',
            'interval_minutes': 1,
            'target_type': 'task',
            'target_key': 'solo',
            'times': 1,
            'enabled': True,
        })
        svc.upsert_schedule({
            'id': 'sched-preset',
            'name': '晚间预设',
            'device_id': dev['id'],
            'kind': 'once',
            'run_at': '2026-11-15T20:00:00+08:00',
            'target_type': 'preset',
            'target_key': preset['id'],
            'enabled': True,
        })

        tl = svc.get_timeline(device_id=dev['id'], hours=2)
        fast_entries = [e for e in tl['entries'] if e['schedule_id'] == 'sched-fast']
        assert len(fast_entries) == MAX_RULE_OCCURRENCES

        tl_full = svc.get_timeline(device_id=dev['id'], hours=24)
        preset_entries = [e for e in tl_full['entries'] if e['schedule_id'] == 'sched-preset']
        assert [e['task_key'] for e in preset_entries] == ['daily', 'foster']
        assert preset_entries[0]['schedule_name'] == '晚间预设'
        assert preset_entries[0]['expected_start'] == '2026-11-15T20:00:00+08:00'
        assert preset_entries[1]['expected_start'] == preset_entries[0]['expected_end']
    finally:
        svc.close()


def test_timeline_foster_and_recent_history(tmp_path):
    now = datetime(2026, 11, 15, 10, 0, 0, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        dev = svc.add_device({'id': 'dev1', 'name': '主力', 'serial': '127.0.0.1:16384'})
        state_dir = tmp_path / '.maaplus/state'
        state_dir.mkdir(parents=True, exist_ok=True)
        due_dt = now + timedelta(hours=3)
        (state_dir / 'foster.json').write_text(
            json.dumps({'next_due': due_dt.timestamp(), 'reason': 'placement confirmed'}),
            encoding='utf-8',
        )
        svc.update_foster_schedule(auto_refoster=True, device_id=dev['id'], auto_start=True)

        # Recent run (2h ago) + old run (15h ago)
        append_queue_history(tmp_path, {
            'id': 'hist-recent',
            'device_id': dev['id'],
            'device_name': dev['name'],
            'task': 'solo',
            'task_name': '单人副本',
            'status': 'done',
            'completed': 5,
            'times': 5,
            'started_at': (now - timedelta(hours=2, minutes=5)).isoformat(timespec='seconds'),
            'finished_at': (now - timedelta(hours=2)).isoformat(timespec='seconds'),
        })
        append_queue_history(tmp_path, {
            'id': 'hist-old',
            'device_id': dev['id'],
            'device_name': dev['name'],
            'task': 'solo',
            'task_name': '单人副本',
            'status': 'done',
            'completed': 5,
            'times': 5,
            'started_at': (now - timedelta(hours=15, minutes=5)).isoformat(timespec='seconds'),
            'finished_at': (now - timedelta(hours=15)).isoformat(timespec='seconds'),
        })

        tl = svc.get_timeline(device_id=dev['id'], hours=24)
        hist_entries = [e for e in tl['entries'] if e['source'] == 'history']
        assert [e['id'] for e in hist_entries] == ['hist-hist-recent']
        assert hist_entries[0]['estimate_seconds'] == 300

        foster_entries = [e for e in tl['entries'] if e['source'] == 'foster']
        assert len(foster_entries) == 1
        assert foster_entries[0]['task_key'] == 'foster'
        assert foster_entries[0]['expected_start'] == due_dt.isoformat(timespec='seconds')
    finally:
        svc.close()


def test_timeline_estimates_history_median_default_and_unknown(tmp_path):
    now = datetime(2026, 11, 15, 10, 0, 0, tzinfo=_SHANGHAI)
    # Seed queue history for solo: 2 completed units in 40s (20s/u) and 4 in 120s (30s/u)
    append_queue_history(tmp_path, {
        'id': 'h1',
        'device_id': 'dev1',
        'task': 'solo',
        'status': 'done',
        'completed': 2,
        'times': 2,
        'started_at': (now - timedelta(hours=3)).isoformat(timespec='seconds'),
        'finished_at': (now - timedelta(hours=3) + timedelta(seconds=40)).isoformat(timespec='seconds'),
    })
    append_queue_history(tmp_path, {
        'id': 'h2',
        'device_id': 'dev1',
        'task': 'solo',
        'status': 'done',
        'completed': 4,
        'times': 4,
        'started_at': (now - timedelta(hours=2)).isoformat(timespec='seconds'),
        'finished_at': (now - timedelta(hours=2) + timedelta(seconds=120)).isoformat(timespec='seconds'),
    })
    # Seed trace run_dir for solo: 1 completed unit in 25s -> samples=[20, 30, 25] -> median = 25s/u
    run_dir = tmp_path / '.maaplus/runs/run_solo_1'
    run_dir.mkdir(parents=True, exist_ok=True)
    t0 = (now - timedelta(hours=1)).isoformat(timespec='seconds')
    t1 = (now - timedelta(hours=1) + timedelta(seconds=25)).isoformat(timespec='seconds')
    (run_dir / 'run.jsonl').write_text(
        json.dumps({'event': 'task.start', 'task': '单人副本', 'ts': t0}) + '\n'
        + json.dumps({'event': 'task.done', 'task': '单人副本', 'completed': 1, 'ts': t1}) + '\n',
        encoding='utf-8',
    )
    # Seed daily queue history: daily completed=5 subflows in 200s -> 1 run unit = 200s (NOT 40s)
    append_queue_history(tmp_path, {
        'id': 'h_daily',
        'device_id': 'dev1',
        'task': 'daily',
        'status': 'done',
        'completed': 5,
        'times': 1,
        'started_at': (now - timedelta(hours=4)).isoformat(timespec='seconds'),
        'finished_at': (now - timedelta(hours=4) + timedelta(seconds=200)).isoformat(timespec='seconds'),
    })

    svc = _make_service(tmp_path, now=now)
    try:
        # Estimate of the composite task itself: without the plan, 'daily' is still one queue item.
        svc.delete_preset('plan-daily')
        dev = svc.add_device({'id': 'dev1', 'name': '主力', 'serial': '127.0.0.1:16384'})
        svc.enqueue(dev['id'], task='solo', times=4)         # history median 25*4 = 100
        svc.enqueue(dev['id'], task='exploration', times=2)  # default 120*2 = 240
        svc.enqueue(dev['id'], task='liudao', times=1)       # default 420
        svc.enqueue(dev['id'], task='daily', times=1)        # history 200
        svc.enqueue(dev['id'], task='golden', times=1)       # unknown -> None

        tl = svc.get_timeline(device_id=dev['id'], hours=24)
        q = {e['task_key']: e for e in tl['entries'] if e['source'] == 'queue'}
        assert q['solo']['estimate_basis'] == 'history' and q['solo']['estimate_seconds'] == 100
        assert q['exploration']['estimate_basis'] == 'default' and q['exploration']['estimate_seconds'] == 240
        assert q['liudao']['estimate_basis'] == 'default' and q['liudao']['estimate_seconds'] == 420
        assert q['daily']['estimate_basis'] == 'history' and q['daily']['estimate_seconds'] == 200
        assert q['golden']['estimate_basis'] == 'unknown' and q['golden']['estimate_seconds'] is None
    finally:
        svc.close()


def test_timeline_api_filter_window_and_remote_lan_access(tmp_path):
    now = datetime(2026, 11, 15, 10, 0, 0, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        d1 = svc.add_device({'id': 'dev1', 'name': '一号机', 'serial': '127.0.0.1:16384'})
        d2 = svc.add_device({'id': 'dev2', 'name': '二号机', 'serial': '127.0.0.1:16386'})
        svc.enqueue(d1['id'], task='solo', times=2)
        svc.upsert_schedule({
            'id': 's-2h',
            'name': '两小时后',
            'device_id': d2['id'],
            'kind': 'once',
            'run_at': '2026-11-15T12:00:00+08:00',
            'target_type': 'task',
            'target_key': 'awakening',
            'times': 2,
            'enabled': True,
        })

        auth = LanAuthManager(lan=True)
        app = create_app(
            service=svc,
            auth_manager=auth,
            lan_ips=['192.168.1.10'],
            owns_service=False,
        )

        # Remote unpaired request -> 401
        unpaired_client = TestClient(app, client=('192.168.1.50', 40001))
        assert unpaired_client.get('/api/timeline', headers={'host': '192.168.1.10:8765'}).status_code == 401

        # Remote paired request -> 200 (operator read-only access)
        pair_res = unpaired_client.post(
            '/api/auth/pair',
            json={'token': auth.pairing_token},
            headers={'host': '192.168.1.10:8765'},
        )
        assert pair_res.status_code == 200

        r_all_1h = unpaired_client.get(
            '/api/timeline?device_id=all&hours=1',
            headers={'host': '192.168.1.10:8765'},
        )
        assert r_all_1h.status_code == 200
        assert [e['device_id'] for e in r_all_1h.json()['entries']] == ['dev1']

        r_d2_24h = unpaired_client.get(
            '/api/timeline?device_id=dev2&hours=24',
            headers={'host': '192.168.1.10:8765'},
        )
        assert r_d2_24h.status_code == 200
        assert [e['device_id'] for e in r_d2_24h.json()['entries']] == ['dev2']

        assert unpaired_client.get(
            '/api/timeline?device_id=missing',
            headers={'host': '192.168.1.10:8765'},
        ).status_code == 404
    finally:
        svc.close()
