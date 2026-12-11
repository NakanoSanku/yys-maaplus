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


def test_removed_foster_auto_renewal_is_ignored_and_its_notices_are_dropped(tmp_path, now_box):
    write_json(tmp_path / '.maaplus/console/schedules.json', {
        'rules': [],
        'foster': {'auto_refoster': True, 'device_id': 'dev1', 'auto_start': False},
        'missed': [{'kind': 'foster', 'rule_id': 'foster', 'name': '寄养到期自动续期', 'missed_at': 'x', 'reason': 'x'}],
        'pending': [{'occurrence_id': 'foster@x', 'kind': 'foster', 'rule_id': 'foster', 'name': '寄养', 'due_at': 'x'}],
    })
    due = datetime(2026, 5, 10, 12, 0, tzinfo=TZ)
    FosterDeadline(device_state_root(tmp_path, '127.0.0.1:16384')).save(due.timestamp(), 'placed')
    svc = _service(tmp_path, now_box)
    try:
        _due(now_box)
        assert svc.scheduler.tick() == []
        state = svc.list_schedules()
        assert 'foster' not in state and state['missed'] == []
        assert all(not queue for queue in svc._queues.values())
        assert 'foster' not in read_json(tmp_path / '.maaplus/console/schedules.json', {})
    finally:
        svc.close()


def _finish_with_timer(svc, device_id, due, *, status='done', verified=True):
    item = svc._pop_next_pending(device_id)
    item.status = status
    item.result = {'status': 'skipped' if status == 'skipped' else 'completed', 'details': {'next_due': due.timestamp()}}
    if verified:
        item.result['details']['readings'] = ['4小时59分', '4小时59分']
    svc._handle_item_finished(device_id, item)
    return item


def test_delegation_completion_rearms_and_queues_collection_at_the_confirmed_time(tmp_path, now_box):
    svc = _service(tmp_path, now_box)
    try:
        svc.add_device({'id': 'dev1', 'serial': 'emulator-5554'})
        svc.enqueue('dev1', task='delegation')
        item = svc._pop_next_pending('dev1')
        due = now_box['dt'] + timedelta(hours=2)
        item.status = 'done'
        item.result = {'status':'completed', 'details':{'mission':'回程', 'next_due':due.timestamp(),
                                                        'readings':['02:00:00', '01:59:59']}}
        svc._handle_item_finished('dev1', item)
        rule, = svc.list_schedules()['rules']
        assert rule['target_key'] == 'delegation' and datetime.fromisoformat(rule['next_run_at']) == due
        svc.start_device = lambda device_id: None
        now_box['dt'] = due - timedelta(seconds=1)
        assert svc.scheduler.tick() == []
        now_box['dt'] = due
        assert svc.scheduler.tick() == [rule['id']]
        upcoming = svc._pop_next_pending('dev1')
        assert upcoming.task == 'delegation' and upcoming.schedule_id == rule['id']
    finally:
        svc.close()


@pytest.mark.parametrize('kind', ['daily', 'interval', 'once'])
def test_editing_task_options_preserves_the_due_time_and_queues_the_new_options(tmp_path, now_box, kind):
    svc = _service(tmp_path, now_box)
    try:
        svc.add_device({'id': 'dev1', 'serial': 'emulator-5554'})
        payload = {'id': 'r1', 'device_id': 'dev1', 'target_key': 'foster', 'kind': kind,
                   'time_hhmm': '20:00', 'interval_minutes': 30, 'run_at': DUE, 'auto_start': False}
        saved = svc.upsert_schedule(payload)
        if kind == 'daily':
            # A confirmed in-game countdown overrides the usual wall-clock occurrence.
            svc.enqueue('dev1', task='foster')
            _finish_with_timer(svc, 'dev1', now_box['dt'] + timedelta(hours=4))
            saved, = svc.list_schedules()['rules']
        now_box['dt'] += timedelta(seconds=20)
        options = {'strategy': 'taiko_only', 'search_scope': 'friends', 'max_pages': 2}
        edited = svc.upsert_schedule({**payload, 'options': options})
        assert edited['next_run_at'] == saved['next_run_at']
        now_box['dt'] = datetime.fromisoformat(saved['next_run_at'])
        assert svc.scheduler.tick() == ['r1']
        queued, = [item for item in svc.get_queue('dev1') if item['schedule_id'] == 'r1']
        assert queued['options'] == options
    finally:
        svc.close()


def test_countdowns_schedule_each_task_and_device_and_rearm_after_firing(tmp_path, now_box):
    write_json(tmp_path / '.maaplus/console/devices.json', {'devices': [
        {'id': 'dev1', 'serial': 'emulator-5554'}, {'id': 'dev2', 'serial': 'emulator-5556'},
    ]})
    first_due = now_box['dt'] + timedelta(hours=4, seconds=18)
    svc = _service(tmp_path, now_box)
    timings = {('dev1', 'foster'): first_due, ('dev1', 'barrier_card'): first_due + timedelta(hours=20),
               ('dev2', 'foster'): first_due + timedelta(minutes=15)}
    try:
        for (device_id, task), due in timings.items():
            options = {'search_scope': 'friends'} if task == 'foster' else {'card_types': ['斗鱼']}
            svc.enqueue(device_id, task=task, options=options)
            _finish_with_timer(svc, device_id, due, status='skipped' if task == 'barrier_card' else 'done')
        rules = {(rule['device_id'], rule['target_key']): rule for rule in svc.list_schedules()['rules']}
        assert {key: datetime.fromisoformat(rule['next_run_at']) for key, rule in rules.items()} == timings
        assert all(rule['cut_in'] for rule in rules.values())
        assert rules['dev1', 'barrier_card']['options'] == {'card_types': ['斗鱼']}
    finally:
        svc.close()

    restarted = _service(tmp_path, now_box)
    try:
        started = []
        restarted.start_device = started.append
        foster = rules['dev1', 'foster']
        now_box['dt'] = first_due - timedelta(seconds=1)
        assert restarted.scheduler.tick() == []
        now_box['dt'] = first_due
        assert restarted.scheduler.tick() == [foster['id']]
        next_due = first_due + timedelta(hours=5, minutes=16)
        item = _finish_with_timer(restarted, 'dev1', next_due)
        assert item.schedule_id == foster['id'] and item.options == {'search_scope': 'friends'} and item.cut_in
        assert started == ['dev1']
        assert restarted.scheduler.tick() == []
        updated = {rule['id']: rule for rule in restarted.list_schedules()['rules']}
        assert len(updated) == 3 and updated[foster['id']]['enabled']
        assert updated[foster['id']]['next_run_at'] == next_due.isoformat()

        barrier = rules['dev1', 'barrier_card']
        restarted.set_schedule_enabled(foster['id'], False)
        restarted.set_schedule_enabled(rules['dev2', 'foster']['id'], False)
        now_box['dt'] = timings['dev1', 'barrier_card']
        assert restarted.scheduler.tick() == [barrier['id']]
        item = _finish_with_timer(restarted, 'dev1', now_box['dt'], status='skipped', verified=False)
        assert item.task == 'barrier_card'
        waiting = next(rule for rule in restarted.list_schedules()['rules'] if rule['id'] == barrier['id'])
        assert waiting['enabled'] and waiting['next_run_at'] == ''
        new_card_due = now_box['dt'] + timedelta(hours=12)
        restarted.enqueue('dev1', task='barrier_card')
        _finish_with_timer(restarted, 'dev1', new_card_due)
        updated = next(rule for rule in restarted.list_schedules()['rules'] if rule['id'] == barrier['id'])
        assert updated['next_run_at'] == new_card_due.isoformat()

        restarted.set_schedule_enabled(barrier['id'], False)
        restarted.enqueue('dev1', task='barrier_card')
        _finish_with_timer(restarted, 'dev1', new_card_due + timedelta(seconds=20))
        assert not next(rule for rule in restarted.list_schedules()['rules'] if rule['id'] == barrier['id'])['enabled']
    finally:
        restarted.close()


def test_first_countdown_rule_respects_a_one_off_task_opt_out(tmp_path, now_box):
    _seed(tmp_path, kind='once', target_key='foster')
    svc = _service(tmp_path, now_box)
    try:
        svc.upsert_schedule({'id': 'r1', 'device_id': 'dev1', 'target_key': 'foster', 'kind': 'once',
                             'run_at': DUE, 'auto_start': False, 'cut_in': False})
        _due(now_box)
        assert svc.scheduler.tick() == ['r1']
        _finish_with_timer(svc, 'dev1', now_box['dt'] + timedelta(hours=4))
        renewal = next(rule for rule in svc.list_schedules()['rules'] if rule['id'] == 'renewal-dev1-foster')
        assert renewal['cut_in'] is False
    finally:
        svc.close()


def test_verified_countdown_updates_the_source_rule_and_unverified_result_keeps_it(tmp_path, now_box):
    _seed(tmp_path, target_key='foster')
    svc = _service(tmp_path, now_box)
    try:
        svc.upsert_schedule({'id': 'r1', 'device_id': 'dev1', 'target_key': '寄养', 'kind': 'interval',
                             'interval_minutes': 1, 'auto_start': False})
        _due(now_box)
        assert svc.scheduler.tick() == ['r1']
        due = now_box['dt'] + timedelta(hours=5)
        _finish_with_timer(svc, 'dev1', due)
        rule, = svc.list_schedules()['rules']
        assert (rule['id'], rule['next_run_at'], rule['auto_start']) == ('r1', due.isoformat(), False)
        svc.enqueue('dev1', task='foster')
        _finish_with_timer(svc, 'dev1', due + timedelta(hours=1), verified=False)
        assert svc.list_schedules()['rules'] == [rule]
    finally:
        svc.close()


@pytest.mark.parametrize('existing_rule', [False, True])
def test_guild_rearms_from_cooldown_then_stops_polling_until_next_noon(tmp_path, now_box, existing_rule):
    now_box['dt'] = datetime(2026, 12, 4, 20, 55, tzinfo=TZ)
    svc = _service(tmp_path, now_box)
    options = {'team_preset': '日常/个突', 'attack_limit': 2}
    due = now_box['dt'].replace(hour=21, minute=0)
    noon = datetime(2026, 12, 5, 12, tzinfo=TZ)
    try:
        svc.add_device({'id': 'dev1', 'serial': 'emulator-5554'})
        svc.start_device = lambda *_args: None
        if existing_rule:
            source = svc.upsert_schedule({'device_id': 'dev1', 'target_key': 'guild', 'kind': 'interval',
                                          'interval_minutes': 30, 'times': 7, 'options': options, 'cut_in': True})
        svc.enqueue('dev1', task='guild', times=7, options=options)
        item = svc._pop_next_pending('dev1')
        item.status = 'done'
        item.result = {'status': 'completed', 'details': {'next_due': due.timestamp(), 'guild_renewal': 'cooldown',
                       'readings': ['下一次数恢复00:06:02', '下一次数恢复00:06:01']}}
        svc._handle_item_finished('dev1', item)
        rule, = svc.list_schedules()['rules']
        assert rule['id'] == (source['id'] if existing_rule else 'renewal-dev1-guild')
        next_run = now_box['dt'] + timedelta(minutes=30) if existing_rule else due
        assert (rule['next_run_at'], rule['times'], rule['options'], rule['cut_in']) == (
            next_run.isoformat(), 7, options, True,
        )

        now_box['dt'] = due
        if existing_rule:
            assert svc.scheduler.tick() == []
            now_box['dt'] = next_run
        assert svc.scheduler.tick() == [rule['id']]
        active = svc._pop_next_pending('dev1')
        assert active.schedule_id == rule['id']
        if existing_rule:
            now_box['dt'] += timedelta(minutes=30)
            assert svc.scheduler.tick() == [rule['id']]
            assert not any(row['status'] == 'pending' for row in svc.get_queue('dev1'))
        active.status = 'skipped'
        active.result = {'status': 'skipped', 'details': {'next_due': noon.timestamp(), 'guild_renewal': 'no_targets'}}
        svc._handle_item_finished('dev1', active)
        saved, = svc.list_schedules()['rules']
        assert saved['next_run_at'] == noon.isoformat()
        now_box['dt'] = noon - timedelta(seconds=1)
        assert svc.scheduler.tick() == []
        now_box['dt'] = noon
        assert svc.scheduler.tick() == [rule['id']]
    finally:
        svc.close()


@pytest.mark.parametrize('interval_minutes', [1, 30])
def test_scheduled_guild_with_zero_attempts_skips_and_only_postpones_its_interval(tmp_path, now_box, interval_minutes):
    from yys.console.history import load_queue_history

    _seed(tmp_path, target_key='guild')
    svc = _service(tmp_path, now_box)
    try:
        svc.start_device = lambda *_args: None
        notices = []
        svc.notifications.destination_for = notices.append
        svc.upsert_schedule({'id': 'r1', 'device_id': 'dev1', 'target_key': 'guild', 'kind': 'interval',
                             'interval_minutes': interval_minutes, 'cut_in': True, 'auto_start': True, 'times': 999})
        _due(now_box)
        assert svc.scheduler.tick() == ['r1']
        rule, = svc.list_schedules()['rules']
        item = svc._pop_next_pending('dev1')
        assert item.schedule_id == 'r1' and item.cut_in
        recovery = now_box['dt'] + timedelta(seconds=297)
        item.status = 'skipped'
        item.result = {'status': 'skipped', 'reason': '寮突挑战次数不足，下一次约在 05-10 12:05:02 恢复',
                       'details': {'guild_renewal': 'cooldown', 'next_due': recovery.timestamp(),
                                   'readings': ['下一次数恢复00:04:57', '下一次数恢复00:04:56']}}
        svc._handle_item_finished('dev1', item)

        expected_at = max(datetime.fromisoformat(rule['next_run_at']), recovery)
        assert svc.list_schedules()['rules'] == [{**rule, 'next_run_at': expected_at.isoformat()}]
        history, = load_queue_history(tmp_path)
        assert history['status'] == 'skipped' and not history['error'] and not notices
        now_box['dt'] = expected_at - timedelta(seconds=1)
        assert svc.scheduler.tick() == []
        now_box['dt'] = expected_at
        assert svc.scheduler.tick() == ['r1']
    finally:
        svc.close()


def test_guild_cooldown_does_not_repeat_in_queue_or_plan_rounds(tmp_path, now_box):
    svc = _service(tmp_path, now_box)
    try:
        svc.add_device({'id': 'dev1', 'serial': 'fake'})
        svc.start_device = lambda *_args: None
        svc.set_queue_loop('dev1', True)
        svc.enqueue('dev1', task='guild')
        due = now_box['dt'] + timedelta(minutes=5)
        outcome = {'status': 'skipped', 'reason': '寮突挑战次数不足',
                   'details': {'guild_renewal': 'cooldown_unread', 'next_due': due.timestamp()}}
        item = svc._pop_next_pending('dev1')
        item.status, item.result = 'skipped', outcome
        svc._handle_item_finished('dev1', item)
        assert svc._pop_next_pending('dev1') is None

        plan = svc.save_preset('混合组合', [{'task': 'guild'}, {'task': 'solo'}], rounds=3)
        svc.apply_preset('dev1', plan['id'])
        item = svc._pop_next_pending('dev1')
        item.status, item.result = 'skipped', outcome
        svc._handle_item_finished('dev1', item)
        for round_number in (1, 2):
            item = svc._pop_next_pending('dev1')
            assert (item.task, item.round) == ('solo', round_number)
            if round_number == 2:
                now_box['dt'] = due
            item.status = 'done'
            svc._handle_item_finished('dev1', item)
        item = svc._pop_next_pending('dev1')
        assert (item.task, item.round) == ('guild', 3)
    finally:
        svc.close()


def test_countdown_schedule_write_recovers_with_the_completed_queue_item(tmp_path, now_box, monkeypatch):
    _seed(tmp_path)
    first = _service(tmp_path, now_box)
    due = now_box['dt'] + timedelta(hours=18)
    try:
        def disk_full(*args, **kwargs):
            raise OSError('disk full')

        first.enqueue('dev1', task='barrier_card')
        with monkeypatch.context() as patch:
            patch.setattr(scheduler_module, 'write_json', disk_full)
            _finish_with_timer(first, 'dev1', due)
        assert [rule['id'] for rule in first.list_schedules()['rules']] == ['r1']
        saved = read_json(tmp_path / '.maaplus/console/queues.json', {})
        completion, = saved['completions'].values()
        assert completion['renewal_pending']
    finally:
        first.close()

    restarted = _service(tmp_path, now_box)
    try:
        rules = {rule['target_key']: rule for rule in restarted.list_schedules()['rules']}
        assert rules['barrier_card']['next_run_at'] == due.isoformat()
        assert not read_json(tmp_path / '.maaplus/console/queues.json', {})['completions']
    finally:
        restarted.close()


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
