from datetime import datetime, timedelta, timezone
import os

import pytest
from fastapi.testclient import TestClient

from yys.console import history
from yys.console.api import create_app
from yys.console.auth import LanAuthManager
from yys.console.history_stats import aggregate_history_stats
from yys.console.models import QueueItem, write_json
from yys.console.service import ConsoleService

LOCAL = timezone(timedelta(hours=8))
NOW = datetime(2026, 12, 7, 12, tzinfo=LOCAL)


def _to_local(stamp):
    return stamp.astimezone(LOCAL) if stamp.tzinfo is not None else stamp.replace(tzinfo=LOCAL)


def _stats(records, *, days=7, device_id=''):
    return aggregate_history_stats(records, days=days, device_id=device_id, now=NOW, to_local=_to_local)


def _record(seconds=60, end=NOW, **fields):
    return {
        'device_id': 'd1', 'task': 'duel', 'task_name': '单人斗技', 'status': 'done',
        'started_at': (end - timedelta(seconds=seconds)).isoformat(), 'finished_at': end.isoformat(),
        **fields,
    }


def test_overview_and_task_durations_use_finished_results_and_confirmed_counts():
    stats = _stats([
        _record(20, completed=1, times=20),
        _record(50, completed=4, status='failed', error='匹配未确认'),
        _record(100, result={'status': 'skipped', 'details': {'target': 9}}),
        _record(10, completed=0, status='cancelled'),
        _record(100, completed=5, task='awakening', task_name='单人觉醒',
                result={'details': {'previewed': True}}),
    ])
    assert stats['overview'] == {
        'runs': 5, 'done': 2, 'failed': 1, 'skipped': 1, 'cancelled': 1,
        'success_rate': 0.4, 'duration_seconds': 280,
    }
    duel, awakening = stats['tasks']
    assert duel == {
        'task': 'duel', 'task_name': '单人斗技', 'runs': 4, 'success_rate': 0.25,
        'average_seconds': 45, 'median_seconds': 35, 'average_unit_seconds': 14,
    }
    assert awakening['average_unit_seconds'] is None


def test_calendar_ranges_and_device_filter_follow_local_completion_time():
    records = [
        _record(end=datetime(2026, 12, 6, 16, 1, tzinfo=timezone.utc),
                started_at='2026-12-06T15:59:00Z', finished_at='2026-12-06T16:01:00Z'),
        _record(end=datetime(2026, 12, 6, 15, 59, tzinfo=timezone.utc), device_id='d2'),
        _record(end=datetime(2026, 12, 1, tzinfo=LOCAL), started_at='2026-11-30T23:59:00'),
        _record(end=datetime(2026, 11, 30, 23, 59, 59, tzinfo=LOCAL)),
        _record(end=datetime(2026, 11, 7, tzinfo=LOCAL)),
        _record(end=datetime(2026, 12, 8, tzinfo=LOCAL)),
    ]
    assert _stats(records, days=1)['daily'] == [{'date': '2026-12-07', 'runs': 1, 'duration_seconds': 120}]
    assert _stats(records, days=1, device_id='d2')['overview']['runs'] == 0
    week = _stats(records, device_id='d1')
    assert week['overview']['runs'] == 2
    assert week['daily'][0] == {'date': '2026-12-01', 'runs': 1, 'duration_seconds': 60}
    assert [entry['runs'] for entry in week['daily']] == [1, 0, 0, 0, 0, 0, 1]
    month = _stats(records, days=30)
    assert month['daily'][0]['date'] == '2026-11-08'
    assert month['overview']['runs'] == 4
    with pytest.raises(ValueError, match='days'):
        _stats(records, days=2)


def test_failure_reasons_normalize_and_sort_by_count_then_latest():
    reasons = [
        _record(end=NOW - timedelta(minutes=5), status='failed', run_id='ab1234567890abcd',
                error='[2026-12-07T11:55:00+08:00] 匹配等待 5 秒超时 run id ab1234567890abcd'),
        _record(end=NOW - timedelta(minutes=1), status='failed', run_id='qa-device2-attempt7',
                result={'reason': '匹配等待 30 秒超时 11:59:00 运行编号 qa-device2-attempt7'}),
        _record(status='failed', error='匹配等待 20 秒超时 run_id=ef1234567890abcd', task='team'),
        _record(end=NOW - timedelta(seconds=4), status='failed', error='匹配等待 9 秒后断开'),
        _record(status='failed', error='匹配等待 9 秒后断开'),
        _record(status='skipped', error='匹配等待 6 秒超时'),
        *(_record(end=NOW - timedelta(hours=1, minutes=index), status='failed',
                  task=f'task_{index}', error='连接失败') for index in range(12)),
    ]
    top = _stats(reasons)['failures']
    assert len(top) == 10
    assert [(entry['task'], entry['reason'], entry['count']) for entry in top[:3]] == [
        ('duel', '匹配等待 … 秒后断开', 2),
        ('duel', '匹配等待 … 秒超时', 2),
        ('team', '匹配等待 … 秒超时', 1),
    ]
    assert top[1]['last_at'] == (NOW - timedelta(minutes=1)).isoformat()
    assert [entry['task'] for entry in top[3:]] == [f'task_{index}' for index in range(7)]


def test_dirty_fields_skip_only_metrics_that_need_them():
    stats = _stats([
        None, [], {}, _record(finished_at={}), _record(finished_at='2026-12-07'),
        _record(finished_at='2026-99-07T00:00:00Z'), _record(status=[]), _record(status='running'),
        _record(started_at='不明', completed=5), _record(-10, status='failed', error=123, result=[]),
        _record(0, completed=True, result={'details': '旧版本'}), _record(30, task=None, completed=3),
        _record(90, task='mail', task_name='领取邮件', completed='2'),
    ])
    assert stats['overview']['runs'] == 5
    assert stats['overview']['duration_seconds'] == 120
    assert stats['overview']['failed'] == 1
    duel, mail = stats['tasks']
    assert duel['runs'] == 3 and duel['average_seconds'] == 0
    assert duel['average_unit_seconds'] is None and mail['average_unit_seconds'] is None
    assert stats['failures'] == []


def test_history_stats_validates_and_uses_existing_read_permissions(tmp_path, monkeypatch):
    service = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: NOW,
                             discovery_runner=lambda *args, **kwargs: None)
    service.add_device({'id': 'd1', 'serial': 'fake1'})
    service.add_device({'id': 'd2', 'serial': 'fake2'})
    path = tmp_path / '.maaplus/console/history.json'
    # Use the host date so the route also passes in other system time zones.
    end = NOW.astimezone()
    row = _record(end=end, id='saved', task='mail', task_name='领取邮件')
    write_json(path, {'items': [None, {**row, 'finished_at': 'invalid'}, row]})
    item = QueueItem(id='second', attempt_id='once', status='failed', task='duel', task_name='单人斗技',
                     error='匹配超时', started_at=(end - timedelta(seconds=20)).isoformat(),
                     finished_at=end.isoformat())
    with service._lock:
        service._record_completion_locked('d2', item, notify=False)
    # A saved entry can coexist with an outstanding completion after a retry.
    history.append_queue_history(tmp_path, {**item.to_dict(), 'id': 'second-once', 'device_id': 'd2'})
    monkeypatch.setattr('yys.console.service.scan_run_history', lambda *_a, **_kw: pytest.fail('scanned CLI traces'))
    auth = LanAuthManager(lan=True)
    app = create_app(service, auth_manager=auth, lan_ips=['192.168.1.10'], owns_service=True)
    url = '/api/history/stats'
    phone = ('192.168.1.50', 1234)
    with TestClient(app, client=phone) as client:
        assert client.get(url).status_code == 401
        assert client.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
        assert client.get(url, headers={'Origin': 'http://foreign.example'}).status_code == 403
        for invalid_days in ('', '0', '2', '31', '7.0', 'week'):
            assert client.get(url, params={'days': invalid_days}).status_code == 422
        result = client.get(url, params={'device_id': ''})
        assert result.status_code == 200
        assert result.headers['Cache-Control'] == 'no-store'
        assert len(result.json()['daily']) == 7
        assert result.json()['overview']['runs'] == 2
        scoped = client.get(url, params={'device_id': 'd2', 'days': 1})
        assert scoped.json()['overview']['failed'] == 1
        assert scoped.json()['overview']['runs'] == 1
        assert client.get(url, params={'device_id': 'missing'}).status_code == 404


def test_queue_history_cache_reuses_json_and_invalidates_by_mtime_or_size(tmp_path, monkeypatch):
    path = tmp_path / '.maaplus/console/history.json'
    write_json(path, {'items': [{'id': 'a', 'result': {'reason': 'x'}}]})
    reads = []
    original = history.read_json
    monkeypatch.setattr(history, 'read_json', lambda *args: reads.append(args[0]) or original(*args))
    first = history.load_queue_history(tmp_path)
    first[0]['result']['reason'] = 'caller mutation'
    assert history.load_queue_history(tmp_path)[0]['result']['reason'] == 'x'
    assert reads == [path]

    stat = path.stat()
    write_json(path, {'items': [{'id': 'b', 'result': {'reason': 'y'}}]})
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000))
    assert history.load_queue_history(tmp_path)[0]['id'] == 'b'
    changed = path.stat()
    assert changed.st_size == stat.st_size
    write_json(path, {'items': [{'id': 'longer-id'}]})
    os.utime(path, ns=(changed.st_atime_ns, changed.st_mtime_ns))
    assert history.load_queue_history(tmp_path)[0]['id'] == 'longer-id'
    assert reads == [path] * 3

    path.unlink()
    assert history.load_queue_history(tmp_path) == []
