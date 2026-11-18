"""Schedule → queue hand-off: one occurrence adds at most one batch, and anything not delivered is visible.

Crashes are injected at each step of ScheduleManager.tick():
record "fired + pending" → enqueue → clear pending.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from yys.console import scheduler as scheduler_module
from yys.console.models import read_json, write_json
from yys.console.scheduler import UNDELIVERED_REASON
from yys.console.service import ConsoleService
from yys.persistence import FosterDeadline, device_state_root

TZ = timezone(timedelta(hours=8))
DUE = '2026-05-10T12:00:00+08:00'


class Crash(BaseException):
    """Stands in for the process dying: not caught by `except Exception`."""


def _service(tmp_path: Path, now_box: dict) -> ConsoleService:
    return ConsoleService(workspace_dir=tmp_path, clock=lambda: now_box['dt'], start_scheduler=False,
                          discovery_runner=lambda *a, **kw: None)


def _seed(tmp_path: Path, *, kind: str = 'interval', target_type: str = 'task', target_key: str = 'solo',
          auto_start: bool = False) -> None:
    write_json(tmp_path / '.maaplus/console/devices.json', {
        'devices': [{'id': 'dev1', 'name': 'Dev 1', 'serial': '127.0.0.1:16384'}],
    })
    write_json(tmp_path / '.maaplus/console/schedules.json', {
        'rules': [{
            'id': 'r1', 'name': 'Rule 1', 'device_id': 'dev1', 'kind': kind, 'interval_minutes': 30,
            'run_at': DUE, 'target_type': target_type, 'target_key': target_key, 'times': 2,
            'auto_start': auto_start, 'enabled': True, 'next_run_at': DUE,
        }],
        'foster': {},
    })


@pytest.fixture
def now_box():
    # Start before the due time so loading the file does not classify the rule as missed.
    return {'dt': datetime(2026, 5, 10, 11, 59, tzinfo=TZ)}


def _due(now_box):
    now_box['dt'] = datetime(2026, 5, 10, 12, 0, 5, tzinfo=TZ)


def _stored(tmp_path: Path) -> dict:
    return read_json(tmp_path / '.maaplus/console/schedules.json', {})


def test_crash_after_recording_before_enqueue_is_visible_and_never_rerun(tmp_path, now_box):
    _seed(tmp_path)
    first = _service(tmp_path, now_box)
    _due(now_box)

    def die(rule, occurrence_id):
        raise Crash()
    first.scheduler._on_trigger = die
    with pytest.raises(Crash):
        first.scheduler.tick()
    assert [entry['occurrence_id'] for entry in _stored(tmp_path)['pending']] == [f'r1@{DUE}']

    restarted = _service(tmp_path, now_box)
    try:
        state = restarted.list_schedules()
        assert [(m['rule_id'], m['missed_at'], m['reason']) for m in state['missed']] == [('r1', DUE, UNDELIVERED_REASON)]
        assert state['rules'][0]['missed_reason'] == UNDELIVERED_REASON
        assert restarted.get_queue('dev1') == []
        assert restarted.scheduler.tick() == []
        assert restarted.get_queue('dev1') == []
        assert _stored(tmp_path)['pending'] == []
    finally:
        restarted.close()
        first.close()


def test_crash_after_enqueue_before_clearing_adds_exactly_one_batch(tmp_path, now_box, monkeypatch):
    _seed(tmp_path)
    first = _service(tmp_path, now_box)
    _due(now_box)
    calls = {'n': 0}

    def flaky_write(path, payload):
        calls['n'] += 1
        if calls['n'] == 2:  # 1 = record fired + pending, 2 = clear pending after delivery
            raise Crash()
        write_json(path, payload)
    monkeypatch.setattr(scheduler_module, 'write_json', flaky_write)
    with pytest.raises(Crash):
        first.scheduler.tick()
    monkeypatch.undo()
    assert len(_stored(tmp_path)['pending']) == 1

    restarted = _service(tmp_path, now_box)
    try:
        queue = restarted.get_queue('dev1')
        assert [(item['task'], item['occurrence_id']) for item in queue] == [('solo', f'r1@{DUE}')]
        assert restarted.list_schedules()['missed'] == []  # it was delivered: no false alarm
        assert restarted.scheduler.tick() == []
        assert len(restarted.get_queue('dev1')) == 1
        assert _stored(tmp_path)['pending'] == []
    finally:
        restarted.close()
        first.close()


def test_failed_record_delivers_nothing_and_retries_next_tick(tmp_path, now_box, monkeypatch):
    _seed(tmp_path)
    svc = _service(tmp_path, now_box)
    try:
        _due(now_box)

        def disk_full(path, payload):
            raise OSError('disk full')
        monkeypatch.setattr(scheduler_module, 'write_json', disk_full)
        with pytest.raises(OSError):
            svc.scheduler.tick()
        assert svc.get_queue('dev1') == []
        assert svc.list_schedules()['rules'][0]['next_run_at'] == DUE  # rolled back, not lost

        monkeypatch.undo()
        assert svc.scheduler.tick() == ['r1']
        assert len(svc.get_queue('dev1')) == 1
        assert svc.scheduler.tick() == []
        assert len(svc.get_queue('dev1')) == 1
    finally:
        svc.close()


def test_enqueue_error_becomes_a_notice_and_is_not_retried(tmp_path, now_box):
    _seed(tmp_path, kind='once')
    svc = _service(tmp_path, now_box)
    try:
        events = []
        svc.broadcaster.publish = lambda event, _orig=svc.broadcaster.publish: (events.append(event), _orig(event))[1]
        _due(now_box)

        def refuse(rule, occurrence_id):
            raise ValueError('设备已删除')
        svc.scheduler._on_trigger = refuse
        assert svc.scheduler.tick() == []
        state = svc.list_schedules()
        assert state['rules'][0]['last_error'] == '设备已删除'
        assert '设备已删除' in state['missed'][0]['reason'] and state['missed'][0]['rule_id'] == 'r1'
        assert any(e.get('type') == 'schedule_missed' and e.get('rule_id') == 'r1' for e in events)
        assert not any(e.get('type') == 'schedule_fired' for e in events)
        assert svc.scheduler.tick() == []
        assert _stored(tmp_path)['pending'] == []
    finally:
        svc.close()


def test_queued_but_auto_start_failed_counts_as_delivered(tmp_path, now_box):
    _seed(tmp_path, auto_start=True)
    svc = _service(tmp_path, now_box)
    try:
        _due(now_box)

        def cannot_start(device_id):
            raise RuntimeError('设备未连接')
        svc.start_device = cannot_start
        assert svc.scheduler.tick() == ['r1']
        state = svc.list_schedules()
        assert state['missed'] == []
        assert state['rules'][0]['last_error'] == '已加入队列，但自动开始失败: 设备未连接'
        assert len(svc.get_queue('dev1')) == 1
    finally:
        svc.close()


def test_foster_hand_off_error_is_visible_instead_of_swallowed(tmp_path, now_box):
    write_json(tmp_path / '.maaplus/console/devices.json', {
        'devices': [{'id': 'dev1', 'name': 'Dev 1', 'serial': '127.0.0.1:16384'}],
    })
    write_json(tmp_path / '.maaplus/console/schedules.json', {
        'rules': [], 'foster': {'auto_refoster': True, 'device_id': 'dev1', 'auto_start': False},
    })
    due = datetime(2026, 5, 10, 12, 0, tzinfo=TZ)
    FosterDeadline(device_state_root(tmp_path, '127.0.0.1:16384')).save(due.timestamp(), 'placed')
    svc = _service(tmp_path, now_box)
    try:
        _due(now_box)

        def refuse(cfg, due_iso, occurrence_id):
            raise ValueError('队列已锁定')
        svc.scheduler._on_foster_trigger = refuse
        assert svc.scheduler.tick() == []  # used to raise out of tick() and vanish in the loop
        state = svc.list_schedules()
        assert state['missed'][0]['kind'] == 'foster' and '队列已锁定' in state['missed'][0]['reason']
        assert state['foster']['missed_due_at']
        assert svc.scheduler.tick() == []
    finally:
        svc.close()


def test_preset_occurrence_is_all_or_nothing_and_deduplicated(tmp_path, now_box):
    _seed(tmp_path)
    svc = _service(tmp_path, now_box)
    try:
        with pytest.raises(ValueError):
            svc.enqueue_batch('dev1', [{'task': 'solo', 'times': 1}, {'task': 'no-such-task'}], occurrence_id='x@1')
        assert svc.get_queue('dev1') == []

        entries = [{'task': 'solo', 'times': 1}, {'task': 'awakening', 'times': 2}]
        assert len(svc.enqueue_batch('dev1', entries, occurrence_id='x@1')) == 2
        assert svc.enqueue_batch('dev1', entries, occurrence_id='x@1') == []
        assert [item['task'] for item in svc.get_queue('dev1')] == ['solo', 'awakening']
        # Manual adds carry no occurrence and are never de-duplicated.
        svc.enqueue('dev1', task='solo', times=1)
        svc.enqueue('dev1', task='solo', times=1)
        assert len(svc.get_queue('dev1')) == 4
    finally:
        svc.close()


def test_scheduled_preset_crash_between_items_cannot_leave_half_a_batch(tmp_path, now_box, monkeypatch):
    _seed(tmp_path, target_type='preset', target_key='p1')
    write_json(tmp_path / '.maaplus/console/queues.json', {
        'queues': {},
        'presets': [{'id': 'p1', 'name': 'P1', 'items': [{'task': 'solo', 'times': 1}, {'task': 'awakening', 'times': 1}]}],
    })
    svc = _service(tmp_path, now_box)
    try:
        _due(now_box)
        saves = []
        original = svc._save_queues_locked
        monkeypatch.setattr(svc, '_save_queues_locked', lambda: (saves.append(1), original())[1])
        assert svc.scheduler.tick() == ['r1']
        assert saves == [1]  # one write for the whole batch
        assert [item['task'] for item in svc.get_queue('dev1')] == ['solo', 'awakening']
    finally:
        svc.close()
