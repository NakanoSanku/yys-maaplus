from datetime import datetime, timedelta, timezone
from threading import Event

from fastapi.testclient import TestClient
import pytest

from yys.console.api import create_app
from yys.console.models import ScheduleRule, read_json, write_json
from yys.console.service import ConsoleService

from .test_console_control_races import build_service


TZ = timezone(timedelta(hours=8))
START = datetime(2026, 5, 10, 12, tzinfo=TZ)
STATE = '.maaplus/console'
RULE = {'id': 'r1', 'device_id': 'd1', 'kind': 'interval', 'interval_minutes': 720,
        'target_key': 'solo', 'times': 2, 'auto_start': False, 'retry_limit': 3, 'retry_delay_minutes': 10}


def open_console(workspace, now):
    return ConsoleService(workspace, clock=lambda: now[0], start_scheduler=False,
                          discovery_runner=lambda *a, **kw: None)


@pytest.fixture
def console(tmp_path):
    now = [START]
    svc = open_console(tmp_path, now)
    svc.add_device({'id': 'd1', 'serial': 'fake'})
    try:
        yield svc, now
    finally:
        svc.close()


def fire(svc, now, rule):
    now[0] = datetime.fromisoformat(rule['next_run_at'])
    assert svc.scheduler.tick() == [rule['id']]


def finish(svc, status, *, details=None, error=''):
    item = svc._pop_next_pending('d1')
    assert item is not None
    item.status, item.error = status, error
    if details is not None:
        item.result = {'details': details}
    svc._handle_item_finished('d1', item)
    return item


def retry_state(svc, rule_id='r1'):
    return next(rule for rule in svc.list_schedules()['rules'] if rule['id'] == rule_id)['retry']


def pending(svc):
    return [item for item in svc.get_queue('d1') if item['status'] == 'pending']


def test_backoff_is_capped_and_each_normal_occurrence_starts_fresh(console):
    svc, now = console
    fire(svc, now, svc.upsert_schedule({**RULE, 'retry_limit': 5}))
    for used, delay in enumerate((10, 20, 40, 80, 120)):
        failure = finish(svc, 'failed')
        assert failure.schedule_retry_attempt == used
        due = now[0] + timedelta(minutes=delay)
        assert retry_state(svc) == {'attempt': used + 1, 'limit': 5, 'next_at': due.isoformat()}
        now[0] = due - timedelta(seconds=1)
        svc.scheduler.tick()
        assert not pending(svc)
        now[0] = due
        svc.scheduler.tick()
        queued, = pending(svc)
        assert (queued['task'], queued['times'], queued['schedule_id']) == ('solo', 2, 'r1')
        assert queued['id'] != failure.id and retry_state(svc) is None
    assert finish(svc, 'failed').schedule_retry_attempt == 5
    assert retry_state(svc) is None
    messages = [row['message'] for row in svc.query_logs('d1')]
    assert any('将在 120 分钟后重试（第 5/5 次）' in message for message in messages)
    assert any('放弃重试（已用完 5 次重试）' in message for message in messages)

    fire(svc, now, svc.list_schedules()['rules'][0])
    assert finish(svc, 'failed').schedule_retry_attempt == 0
    assert retry_state(svc)['attempt'] == 1


@pytest.mark.parametrize(('status', 'error', 'details'), [
    ('done', '', None),
    ('skipped', '', None),
    ('skipped', 'skipped by user', None),
    ('cancelled', 'stopped by user', None),
    ('failed', 'stopped by user', None),
    ('pending', '', {'manual_input_required': True}),
    ('failed', '', {'manual_input_required': True}),
])
def test_other_outcomes_and_manual_holds_do_not_retry(console, status, error, details):
    svc, now = console
    fire(svc, now, svc.upsert_schedule(RULE))
    finish(svc, status, details=details, error=error)
    assert retry_state(svc) is None


def test_stopping_a_scheduled_worker_during_a_failure_does_not_retry(tmp_path, monkeypatch):
    building, release = Event(), Event()

    def builder(**_kwargs):
        building.set()
        assert release.wait(5)
        raise RuntimeError('fixture network failure')

    svc = build_service(tmp_path, monkeypatch, builder=builder)
    try:
        saved = svc.upsert_schedule({**RULE, 'auto_start': True})
        svc._handle_schedule_trigger(ScheduleRule.from_dict(saved), 'r1@fixture')
        assert building.wait(5)
        svc.stop_device('d1')
        release.set()
        svc.pool.get('d1').join(5)
        row, = svc.get_queue('d1')
        assert (row['status'], row['error']) == ('cancelled', 'stopped by user')
        assert retry_state(svc) is None
    finally:
        release.set()
        svc.close()


def test_retrying_a_preset_item_preserves_only_its_parameters_and_uses_rule_auto_start(console, monkeypatch):
    svc, now = console
    options = {'strategy': 'taiko_only', 'max_pages': 2}
    plan = svc.save_preset('日常', [{'task': 'foster', 'times': 1, 'options': options},
                                {'task': 'mail', 'times': 1}], rounds=2)
    started = []
    monkeypatch.setattr(svc, 'start_device', started.append)
    rule = {**RULE, 'target_type': 'preset', 'target_key': plan['id'], 'times': None}
    fire(svc, now, svc.upsert_schedule(rule))
    original = finish(svc, 'failed')
    assert finish(svc, 'done').task == 'mail'
    assert not pending(svc) and not started
    assert svc.upsert_schedule({**rule, 'auto_start': True})['retry']['attempt'] == 1
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    queued, = pending(svc)
    assert (queued['task'], queued['times'], queued['options'], queued['schedule_id'], queued['group_id']) == (
        original.task, 1, options, 'r1', '',
    )
    assert started == ['d1']
    finish(svc, 'done')
    now[0] += timedelta(minutes=30)
    svc.scheduler.tick()
    assert not pending(svc) and retry_state(svc) is None


def test_preset_failures_share_one_occurrences_retry_limit_across_restart(console, tmp_path):
    svc, now = console
    plan = svc.save_preset('日常', [{'task': 'mail'}, {'task': 'foster'}, {'task': 'agency'}])
    fire(svc, now, svc.upsert_schedule({**RULE, 'retry_limit': 2, 'target_type': 'preset', 'target_key': plan['id']}))
    originals = [finish(svc, 'failed') for _ in range(3)]
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    assert [(row['task'], row['schedule_retry_attempt']) for row in pending(svc)] == [('mail', 1), ('foster', 2)]
    assert len({row['occurrence_id'] for row in pending(svc)} | {item.occurrence_id for item in originals}) == 1
    succeeded = finish(svc, 'done')
    svc.remove_queue_item('d1', succeeded.id)
    svc.close()

    reopened = open_console(tmp_path, now)
    try:
        finish(reopened, 'failed')
        assert retry_state(reopened) is None
        stored = read_json(tmp_path / STATE / 'queues.json', {})
        assert stored['schedule_retry_counts'] == {}
        assert not pending(reopened)
    finally:
        reopened.close()


@pytest.mark.parametrize('change', ['delete', 'disable', 'target', 'options', 'times', 'timing', 'device', 'safe_mode'])
def test_changes_discard_a_pending_retry(console, change):
    svc, now = console
    fire(svc, now, svc.upsert_schedule(RULE))
    finish(svc, 'failed')
    assert retry_state(svc)
    if change == 'delete':
        svc.delete_schedule('r1')
        svc.upsert_schedule(RULE)
    elif change == 'disable':
        assert svc.set_schedule_enabled('r1', False)['retry'] is None
        svc.set_schedule_enabled('r1', True)
    elif change == 'device':
        svc.update_device('d1', {'enabled': False})
        svc.update_device('d1', {'enabled': True})
    elif change == 'safe_mode':
        svc.update_device('d1', {'safe_mode': True})
        svc.update_device('d1', {'safe_mode': False})
    else:
        patch = {'target': {'target_key': 'awakening'}, 'options': {'options': {'team_preset': '1-1'}},
                 'times': {'times': 3}, 'timing': {'interval_minutes': 1}}[change]
        assert svc.upsert_schedule({**RULE, **patch})['retry'] is None
        svc.upsert_schedule(RULE)
    assert retry_state(svc) is None
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    assert not pending(svc)
    logs = svc.query_logs('d1')
    assert sum(row['event'] == 'schedule.retry_abandoned' for row in logs) == 1


def test_editing_a_presets_contents_discards_its_pending_retry(console):
    svc, now = console
    preset = svc.save_preset('日常', [{'task': 'mail'}])
    fire(svc, now, svc.upsert_schedule({**RULE, 'target_type': 'preset', 'target_key': preset['id']}))
    finish(svc, 'failed')
    svc.save_preset('改名', [{'task': 'mail'}], preset_id=preset['id'])
    assert retry_state(svc)
    svc.save_preset('改名', [{'task': 'foster'}], preset_id=preset['id'])
    assert retry_state(svc) is None
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    assert not pending(svc)


@pytest.mark.parametrize('field', ['enabled', 'safe_mode'])
def test_an_ineligible_device_does_not_schedule_a_retry(console, field):
    svc, now = console
    fire(svc, now, svc.upsert_schedule(RULE))
    svc.update_device('d1', {field: field == 'safe_mode'})
    finish(svc, 'failed')
    assert retry_state(svc) is None


def test_removing_a_scheduled_queue_item_does_not_retry(console):
    svc, now = console
    fire(svc, now, svc.upsert_schedule(RULE))
    svc.remove_queue_item('d1', pending(svc)[0]['id'])
    assert not pending(svc) and retry_state(svc) is None


def test_deleting_the_failed_queue_item_cancels_its_wait(console):
    svc, now = console
    fire(svc, now, svc.upsert_schedule(RULE))
    item = finish(svc, 'failed')
    svc.remove_queue_item('d1', item.id)
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    assert not pending(svc) and retry_state(svc) is None
    assert any('队列项已移除' in row['message'] for row in svc.query_logs('d1'))


@pytest.mark.parametrize('interval', [8, 10])
def test_normal_occurrence_preempts_only_a_later_retry(console, interval):
    svc, now = console
    fire(svc, now, svc.upsert_schedule({**RULE, 'interval_minutes': interval}))
    finish(svc, 'failed')
    assert bool(retry_state(svc)) is (interval == 10)
    now[0] += timedelta(minutes=interval)
    svc.scheduler.tick()
    assert len(pending(svc)) == (2 if interval == 10 else 1)


@pytest.mark.parametrize('elapsed', [3, 14])
def test_one_off_pending_retry_survives_restart_and_runs_once(console, tmp_path, elapsed):
    svc, now = console
    when = now[0] + timedelta(minutes=1)
    fire(svc, now, svc.upsert_schedule({**RULE, 'kind': 'once', 'run_at': when.isoformat()}))
    finish(svc, 'failed')
    wait = retry_state(svc)
    assert wait['attempt'] == 1
    svc.close()
    now[0] += timedelta(minutes=elapsed)
    reopened = open_console(tmp_path, now)
    try:
        assert retry_state(reopened) == wait
        reopened.scheduler.tick()
        if elapsed < 10:
            assert not pending(reopened)
            now[0] = datetime.fromisoformat(wait['next_at'])
            reopened.scheduler.tick()
        reopened.scheduler.tick()
        queued, = pending(reopened)
        assert queued['schedule_retry_attempt'] == 1
        assert retry_state(reopened) is None
        assert not reopened.list_schedules()['missed']
    finally:
        reopened.close()


def test_retry_handoff_is_atomic_and_recovers_after_write_failure(console, tmp_path, monkeypatch):
    svc, now = console
    fire(svc, now, svc.upsert_schedule(RULE))
    finish(svc, 'failed')
    now[0] += timedelta(minutes=10)

    def disk_full(*_args, **_kwargs):
        raise OSError('disk full')

    with monkeypatch.context() as patch:
        patch.setattr('yys.console.service.write_json', disk_full)
        svc.scheduler.tick()
        assert retry_state(svc)['attempt'] == 1
        assert not pending(svc)
    svc.scheduler.tick()
    assert len(pending(svc)) == 1 and retry_state(svc) is None
    saved = read_json(tmp_path / STATE / 'queues.json', {})
    assert all('retry' not in row for row in saved['completions'].values())
    assert len([row for row in saved['queues']['d1'] if row['status'] == 'pending']) == 1


def test_editing_the_target_of_a_fired_one_off_discards_its_retry(console):
    svc, now = console
    when = now[0] + timedelta(minutes=1)
    payload = {**RULE, 'kind': 'once', 'run_at': when.isoformat()}
    fire(svc, now, svc.upsert_schedule(payload))
    finish(svc, 'failed')
    assert retry_state(svc)
    now[0] += timedelta(seconds=10)
    saved = svc.upsert_schedule({**payload, 'target_key': 'awakening'})
    assert saved['target_key'] == 'awakening' and saved['next_run_at'] == '' and saved['retry'] is None
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    assert not pending(svc)


def test_damaged_retry_records_are_ignored_individually_on_restart(console, tmp_path):
    svc, now = console
    plan = svc.save_preset('日常', [{'task': 'mail'}, {'task': 'foster'}, {'task': 'agency'}])
    fire(svc, now, svc.upsert_schedule({**RULE, 'target_type': 'preset', 'target_key': plan['id']}))
    for _ in range(3):
        finish(svc, 'failed')
    svc.close()
    queue_path = tmp_path / STATE / 'queues.json'
    saved = read_json(queue_path, {})
    entries = {row['entry']['task']: row for row in saved['completions'].values()}
    entries['mail']['retry']['next_at'] = 'bad time'
    del entries['agency']['retry']['revision']
    write_json(queue_path, saved)
    now[0] += timedelta(minutes=11)
    reopened = open_console(tmp_path, now)
    try:
        assert retry_state(reopened)['attempt'] == 1
        reopened.scheduler.tick()
        assert [row['task'] for row in pending(reopened)] == ['foster']
        assert retry_state(reopened) is None
    finally:
        reopened.close()


def test_countdown_and_failure_retry_are_exclusive_for_each_completion(console):
    svc, now = console
    fire(svc, now, svc.upsert_schedule({**RULE, 'target_key': 'foster', 'times': 1}))
    next_due = now[0] + timedelta(hours=5)
    details = {'next_due': next_due.timestamp(), 'readings': ['5小时', '5小时']}
    finish(svc, 'failed', details=details)
    waiting, = svc.list_schedules()['rules']
    assert waiting['retry'] and waiting['next_run_at'] != next_due.isoformat()
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    finish(svc, 'done', details=details)
    renewed, = svc.list_schedules()['rules']
    assert renewed['id'] == 'r1'
    assert renewed['next_run_at'] == next_due.isoformat() and renewed['retry'] is None


@pytest.mark.parametrize(('key', 'value', 'message'), [
    ('retry_limit', -1, '重试次数'), ('retry_limit', 6, '重试次数'),
    ('retry_limit', True, '重试次数'), ('retry_limit', '3', '重试次数'),
    ('retry_delay_minutes', 0, '重试间隔'), ('retry_delay_minutes', 121, '重试间隔'),
    ('retry_delay_minutes', 2.5, '重试间隔'), ('retry_delay_minutes', None, '重试间隔'),
])
def test_api_rejects_invalid_retry_fields_on_create_and_edit(console, key, value, message):
    svc, _now = console
    with TestClient(create_app(service=svc)) as client:
        invalid = client.post('/api/schedules', json={**RULE, key: value})
        assert invalid.status_code == 400 and message in invalid.json()['detail']
        saved = client.post('/api/schedules', json=RULE).json()
        assert saved['retry_limit'] == 3 and saved['retry_delay_minutes'] == 10 and saved['retry'] is None
        invalid = client.post('/api/schedules', json={**RULE, key: value})
        assert invalid.status_code == 400 and message in invalid.json()['detail']
        assert client.get('/api/schedules').json()['rules'] == [saved]


def test_a_legacy_rule_without_retry_settings_loads_with_defaults(tmp_path):
    write_json(tmp_path / STATE / 'schedules.json', {
        'rules': [{key: value for key, value in RULE.items() if not key.startswith('retry_')}],
    })
    svc = open_console(tmp_path, [START])
    try:
        rule, = svc.list_schedules()['rules']
        assert (rule['retry_limit'], rule['retry_delay_minutes'], rule['retry']) == (0, 5, None)
    finally:
        svc.close()

def test_scheduled_retry_keeps_its_original_account_after_active_account_changes(console):
    from yys.persistence import Journal, device_state_root
    svc, now = console
    profiles = {key: {'id': key, 'name': key, 'channel': '本机', 'login_id': key,
                      'server': '测试', 'role': key, 'config_file': 'config.toml'} for key in ('a', 'b')}
    svc.update_device('d1', {'accounts': profiles, 'confirm_account_switch': True})
    fire(svc, now, svc.upsert_schedule({**RULE, 'account_id': 'a'}))
    assert finish(svc, 'failed').account_id == 'a'
    root = device_state_root(svc.workspace_dir, svc._ensure_device('d1').identity)
    Journal('active_account', root).write({'id': 'b'})
    now[0] += timedelta(minutes=10)
    svc.scheduler.tick()
    assert [row['account_id'] for row in pending(svc)] == ['a']
