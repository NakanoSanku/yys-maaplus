"""Damaged saved state and orphaned records must not stop the console or its schedules."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from yys.console.history import load_queue_history
from yys.console.models import write_json
from yys.console.service import ConsoleService

from .test_console_plans import loop_plan, service

TZ = timezone(timedelta(hours=8))
STATE = '.maaplus/console'


def make_service(tmp_path: Path, *, clock=None) -> ConsoleService:
    return ConsoleService(tmp_path, clock=clock, start_scheduler=False, discovery_runner=lambda *a, **kw: None)


def rule(rule_id: str, **fields) -> dict:
    return {'id': rule_id, 'name': rule_id, 'device_id': 'dev1', 'kind': 'interval', 'interval_minutes': 60,
            'target_type': 'task', 'target_key': 'solo', 'times': 1, 'auto_start': False, **fields}


def test_a_corrupt_state_file_is_set_aside_and_the_console_still_starts(tmp_path):
    state = tmp_path / STATE
    write_json(state / 'devices.json', {'devices': [{'id': 'dev1', 'name': 'Dev 1', 'serial': 'fake'}]})
    (state / 'queues.json').write_text('{"queues": {"dev1": [', encoding='utf-8')
    (state / 'schedules.json').write_text('', encoding='utf-8')

    svc = make_service(tmp_path)
    try:
        assert [device['id'] for device in svc.list_devices()] == ['dev1']
        assert svc.get_queue('dev1') == []
        assert svc.list_schedules() == {'rules': [], 'missed': []}
        kept = list(state.glob('queues.json.corrupt-*'))
        assert len(kept) == 1 and kept[0].read_text(encoding='utf-8') == '{"queues": {"dev1": ['
    finally:
        svc.close()


def test_unreadable_records_are_dropped_one_by_one(tmp_path):
    state = tmp_path / STATE
    write_json(state / 'devices.json', {'devices': [
        {'name': 'no id'}, 'not a record', {'id': 'dev1', 'name': 'Dev 1', 'serial': 'fake'},
    ]})
    write_json(state / 'queues.json', {
        'queues': {'dev1': [
            {'task': 'solo'},
            {'id': 'bad-times', 'task': 'solo', 'times': 'many'},
            {'id': 'kept', 'task': 'solo', 'times': 2},
        ]},
        'presets': [{'name': 'no id', 'items': []},
                    {'id': 'p1', 'name': '方案', 'items': [{'task': 'solo', 'times': 1}]}],
        'plan_runs': {'plan-broken': {'name': '残缺'}},
        'completions': {
            'no-entry': {'history_pending': True},
            'bare': {'entry': {'id': 'q1-a1', 'task': 'solo', 'status': 'done'}, 'history_pending': True},
        },
    })
    write_json(state / 'schedules.json', {'rules': [
        {'name': 'no id'}, rule('bad-weekday', kind='daily', weekdays=['x']), rule('good'),
    ]})

    svc = make_service(tmp_path)
    try:
        assert [device['id'] for device in svc.list_devices()] == ['dev1']
        assert [item['id'] for item in svc.get_queue('dev1')] == ['kept']
        assert [preset['id'] for preset in svc.list_presets()] == ['p1', 'daily-collection']
        assert svc._plan_runs == {}
        assert [saved['id'] for saved in svc.list_schedules()['rules']] == ['good']
        # The record without an entry is dropped; the bare one is written to history and settled.
        assert svc._completions == {}
        assert [row['id'] for row in load_queue_history(tmp_path)] == ['q1-a1']
    finally:
        svc.close()


def test_one_unusable_rule_or_failing_housekeeping_does_not_stop_other_schedules(tmp_path):
    now = {'dt': datetime(2026, 5, 10, 12, 0, tzinfo=TZ)}
    state = tmp_path / STATE
    write_json(state / 'devices.json', {'devices': [{'id': 'dev1', 'name': 'Dev 1', 'serial': 'fake'}]})
    svc = make_service(tmp_path, clock=lambda: now['dt'])
    try:
        svc.upsert_schedule(rule('good'))
        svc.upsert_schedule(rule('bad'))
        with svc.scheduler._lock:
            svc.scheduler._rules['bad'].next_run_at = 'not a time'

        def failing_poll():
            raise RuntimeError('housekeeping broke')
        svc.scheduler._on_poll = failing_poll

        now['dt'] += timedelta(hours=2)
        assert svc.scheduler.tick() == ['good']
        rules = {saved['id']: saved for saved in svc.list_schedules()['rules']}
        assert '计划时间无效' in rules['bad']['last_error']
        assert [item['task'] for item in svc.get_queue('dev1')] == ['solo']
    finally:
        svc.close()


def test_missed_notices_are_capped(tmp_path):
    state = tmp_path / STATE
    write_json(state / 'schedules.json', {
        'rules': [],
        'missed': [{'kind': 'schedule', 'rule_id': f'r{index}', 'name': '', 'device_id': 'dev1',
                    'missed_at': '', 'reason': ''} for index in range(500)],
    })
    svc = make_service(tmp_path)
    try:
        missed = svc.list_schedules()['missed']
        assert len(missed) == 200 and missed[-1]['rule_id'] == 'r499'
    finally:
        svc.close()


def test_deleting_a_device_removes_its_schedules_and_plan_runs(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        svc.add_device({'id': 'd2', 'serial': 'fake2'})
        loop_plan(svc, 3)
        svc.upsert_schedule({**rule('own'), 'device_id': 'd1'})
        svc.upsert_schedule({**rule('other'), 'device_id': 'd2'})
        assert svc._plan_runs

        svc.delete_device('d1')

        assert svc._plan_runs == {}
        assert [saved['id'] for saved in svc.list_schedules()['rules']] == ['other']
    finally:
        svc.close()


def test_skipping_the_last_waiting_task_of_a_plan_round_starts_the_next_round(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        loop_plan(svc, 2)
        assert svc.skip_device('d1')['mode'] == 'pending'
        assert svc.skip_device('d1')['mode'] == 'pending'

        queue = svc.get_queue('d1')
        assert [(item['task'], item['status'], item['round']) for item in queue] == [
            ('exploration', 'skipped', 1), ('personal', 'skipped', 1),
            ('exploration', 'pending', 2), ('personal', 'pending', 2),
        ]

        svc.skip_device('d1')
        svc.skip_device('d1')
        assert svc._plan_runs == {}
        assert svc.skip_device('d1') == {'skipped': False, 'mode': 'empty'}
    finally:
        svc.close()


def test_updating_a_device_keeps_queue_owned_fields_and_rolls_back_a_failed_save(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        svc.set_queue_loop('d1', True)
        updated = svc.update_device('d1', {'name': '新名字', 'serial': 'fake-b'})
        assert (updated['name'], updated['serial'], updated['queue_loop']) == ('新名字', 'fake-b', True)

        def fail(*_args, **_kwargs):
            raise OSError('disk full')
        monkeypatch.setattr('yys.console.service.write_json', fail)
        try:
            svc.update_device('d1', {'name': '不会保存'})
        except OSError:
            pass
        else:
            raise AssertionError('the failed save must be reported')
        monkeypatch.undo()
        assert svc._ensure_device('d1').name == '新名字'
    finally:
        svc.close()
