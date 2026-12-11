"""Queue editing and replay use the actual durable claim/finish path without a device."""
from copy import deepcopy
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.history import load_queue_history
from yys.console.models import QueueItem, read_json
from yys.console.service import ConsoleService
from yys.settings import Settings
from yys.tasks import task_run_settings


@pytest.mark.parametrize('mode', ['leader', 'member'])
def test_qiling_teams_use_the_device_profile_for_their_target(mode):
    defaults = Settings()
    settings = replace(defaults, qiling=replace(defaults.qiling, mode=mode))

    with pytest.raises(ValueError, match='组队请使用「按设备配置」'):
        task_run_settings(settings, 'qiling', 1, options={'target': '火灵'})
    with pytest.raises(ValueError, match='组队请使用「按设备配置」'):
        task_run_settings(settings, 'qiling', 1, options={'target_policy': 'existing_only'})

    effective, _ = task_run_settings(settings, 'qiling', 1)
    assert effective.qiling == settings.qiling
    overridden, _ = task_run_settings(settings, 'qiling', 1, options={'teammate_wait_seconds': 60})
    assert overridden.qiling == replace(settings.qiling, teammate_wait_seconds=60)


def test_qiling_invitation_wait_cannot_change_a_single_player_task():
    with pytest.raises(ValueError, match='契灵等候时限适用于队长或队员'):
        task_run_settings(Settings(), 'qiling', 1, options={'teammate_wait_seconds': 60})


def test_event_run_validates_the_effective_title_and_original_enablement():
    from yys.console.config_store import prepare_task_settings
    from yys.tasks import find_task

    defaults = Settings()
    title = {'page_title': '  梦境回廊（第二章）  '}
    effective, _ = prepare_task_settings(defaults, find_task('monthly'), 1, options=title)
    assert effective.monthly.page_title == '梦境回廊（第二章）'
    assert defaults.monthly.page_title == ''


@pytest.fixture
def svc(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **k: None)
    service.add_device({'id': 'd1', 'serial': 'fake'})
    yield service
    service.close()


def test_activity_titles_survive_a_combination_and_a_direct_schedule(svc):
    preset = svc.save_preset('活动任务', [
        {'task': 'monthly', 'times': 2, 'options': {'page_title': '  梦境回廊  '}},
    ])
    svc.apply_preset('d1', preset['id'])
    assert svc.get_queue('d1')[0]['options'] == {'page_title': '梦境回廊'}

    rule = svc.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'ultra',
                                'times': 1, 'options': {'page_title': '  祸至无日  '}, 'auto_start': False})
    saved = next(item for item in svc.list_schedules()['rules'] if item['id'] == rule['id'])
    assert saved['options'] == {'page_title': '祸至无日'}
    for retired in ({'mode': 'preview'}, {'genji_boss': 2}):
        with pytest.raises(ValueError, match='Task options are not supported'):
            svc.enqueue('d1', task='monthly', times=1, options={'page_title': '梦境回廊', **retired})


def test_card_priority_is_applied_from_a_schedule(svc):
    options = {'card_types': ['斗鱼', '太鼓']}
    rule = svc.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'barrier_card',
                                'times': 1, 'options': options, 'auto_start': False})
    assert rule['options'] == options
    defaults = Settings()
    effective, _ = task_run_settings(defaults, 'barrier_card', 1, options=rule['options'])
    assert effective.barrier_card.card_types == ('斗鱼', '太鼓')
    assert defaults.barrier_card.card_types == ('太鼓',)
    with pytest.raises(ValueError, match='Task options are not supported'):
        svc.enqueue('d1', task='barrier_card', times=1, options={**options, 'mode': 'preview'})


def test_hyakki_ticket_limits_survive_the_preset_and_schedule(svc):
    play = {'ticket_reserve': 3500, 'throw_interval_ms': 1500}
    plan = svc.save_preset('百鬼保留门票', [{'task': 'hyakki', 'times': 2, 'options': play}])
    svc.apply_preset('d1', plan['id'])
    assert svc.get_queue('d1')[-1]['options'] == play
    play_rule = svc.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'hyakki',
                                     'times': 1, 'options': play, 'auto_start': False})
    effective, _ = task_run_settings(Settings(), 'hyakki', 1, options=play_rule['options'])
    assert effective.hyakki.throw_interval_ms == 1500 and play_rule['options'] == play
    with pytest.raises(ValueError, match='投豆间隔'):
        svc.enqueue('d1', task='hyakki', times=1, options={'throw_interval_ms': 1100})
    for reserved in (True, -1, 1_000_000):
        with pytest.raises(ValueError, match='至少保留门票'):
            svc.enqueue('d1', task='hyakki', times=1, options={'ticket_reserve': reserved})


def test_personal_strategy_survives_a_plan_and_a_schedule(svc):
    from yys.console.config_store import record_task_parameters

    fight = {'strategy': 'off', 'attack_limit': 2}
    plan = svc.save_preset('个人突破', [{'task': 'personal', 'options': fight}])
    svc.apply_preset('d1', plan['id'])
    assert [entry['options'] for entry in svc.get_queue('d1')] == [fight]
    rule = svc.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'personal',
                                'options': fight, 'auto_start': False})
    assert rule['options'] == fight
    base = Settings(personal=replace(Settings().personal, strategy='drop', preset_enabled=True))
    effective, _ = task_run_settings(base, 'personal', 2, options=fight)
    assert effective.personal.strategy == 'off' and effective.personal.preset_enabled
    assert record_task_parameters('personal', effective.personal, 2)['options']['strategy'] == 'off'
    with pytest.raises(ValueError, match='个人突破策略'):
        svc.enqueue('d1', task='personal', options={'strategy': 'unknown'})


def test_guild_scan_limit_survives_a_plan_and_schedule(svc):
    fight = {'max_scrolls': 0}
    plan = svc.save_preset('寮突破', [{'task': 'guild', 'options': fight}])
    svc.apply_preset('d1', plan['id'])
    assert [entry['options'] for entry in svc.get_queue('d1')] == [fight]
    rule = svc.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'guild',
                                'options': fight, 'auto_start': False})
    assert rule['options'] == fight
    defaults = Settings(guild=replace(Settings().guild, preset_enabled=True))
    effective, _ = task_run_settings(defaults, 'guild', 1, options=rule['options'])
    assert effective.guild.max_scrolls == 0 and defaults.guild.max_scrolls == 4
    for invalid in (-1, True, 5):
        with pytest.raises(ValueError, match='最多向下翻页'):
            svc.enqueue('d1', task='guild', options={'max_scrolls': invalid})


def test_investigation_entry_wait_round_trips_through_plan_and_schedule(svc):
    from yys.console.config_store import record_task_parameters

    options = {'search_mode': 'current', 'stop_target': '镇墓兽', 'start_wait_seconds': 5}
    plan = svc.save_preset('探查入战', [{'task': 'investigation', 'times': 2, 'options': options}])
    svc.apply_preset('d1', plan['id'])
    assert svc.get_queue('d1')[0]['options'] == options
    rule = svc.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'investigation',
                                'times': 2, 'options': options, 'auto_start': False})
    assert rule['options'] == options
    effective, overrides = task_run_settings(Settings(), 'investigation', 2, options=rule['options'])
    assert overrides == {'investigation': {'times': 2}}
    assert record_task_parameters('investigation', effective.investigation, 2) == {
        'times': 2, 'options': {**options, 'team_preset': False},
    }
    with pytest.raises(ValueError, match='入战等待时限'):
        svc.enqueue('d1', task='investigation', options={'start_wait_seconds': 8})


def finish(svc, status='done'):
    item = svc._pop_next_pending('d1')
    assert item is not None
    item.status, item.completed = status, item.times or 1
    svc._handle_item_finished('d1', item)
    return item


def test_once_only_task_rejected_before_queue_preset_or_schedule_is_saved(svc):
    entry = {'task': 'barrier_card', 'times': 3, 'options': {'card_types': ['太鼓']}}
    with pytest.raises(ValueError, match='每次执行一次'):
        svc.enqueue_batch('d1', [{'task': 'solo', 'times': 2}, entry])
    with pytest.raises(ValueError, match='每次执行一次'):
        svc.save_preset('无效方案', [entry])
    with pytest.raises(ValueError, match='每次执行一次'):
        svc.upsert_schedule({'device_id': 'd1', 'name': '无效计划', 'kind': 'interval', 'interval_minutes': 10,
                             'target_type': 'task', 'target_key': 'barrier_card', 'times': 3})
    assert svc.get_queue('d1') == []
    assert all(preset['name'] != '无效方案' for preset in svc.list_presets())
    assert svc.list_schedules()['rules'] == []


def test_edit_persists_and_preserves_duplicate_loop_slots(svc, tmp_path):
    first = svc.enqueue('d1', task='solo', times=2)
    second = svc.enqueue('d1', task='solo', times=5)
    queue = svc.repeat_queue('d1', [first['id'], second['id']], rounds=3)
    svc.update_queue_item('d1', queue[1]['id'], {'times': 30, 'task': 'personal'})
    finish(svc)
    finish(svc)
    queue = svc.get_queue('d1')
    assert [(q['task'], q['times'], q['round'], q['plan_index']) for q in queue] == [
        ('solo', 2, 2, 0), ('personal', 30, 2, 1)]
    svc.close()
    restored = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **k: None)
    try:
        assert restored.get_queue('d1') == queue
        finish(restored)
        finish(restored)
        assert [(q['task'], q['times'], q['round']) for q in restored.get_queue('d1')] == [
            ('solo', 2, 3), ('personal', 30, 3)]
    finally:
        restored.close()


@pytest.mark.parametrize('patch', [{'times': 0}, {'times': True}, {'times': 1.5}, {'times': '3'},
                                  {'task': 'missing'}, {'task': 'daily'}, {'task': 'mail', 'times': 3},
                                  {'options': {'auto_summon': True}}, {}, {'expected_status': 'pending'},
                                  {'times': 4, 'expected_status': 'invalid'}])
def test_invalid_edits_do_not_mutate_queue(svc, patch):
    item = svc.enqueue('d1', task='solo', times=2)
    before = svc.get_queue('d1')
    with pytest.raises(ValueError):
        svc.update_queue_item('d1', item['id'], patch)
    assert svc.get_queue('d1') == before


def test_claimed_item_is_locked_and_finished_edit_requeues(svc):
    original = svc.enqueue('d1', task='solo', times=2)
    claimed = svc._pop_next_pending('d1')
    with pytest.raises(ValueError, match='停止'):
        svc.update_queue_item('d1', original['id'], {'times': 4})
    claimed.status = 'done'
    svc._handle_item_finished('d1', claimed)
    svc.update_queue_item('d1', original['id'], {'times': 4})
    updated = svc.get_queue('d1')[0]
    assert updated['status'] == 'pending' and updated['times'] == 4
    assert updated['completed'] == 0 and updated['attempt_id'] == ''


def test_queue_edit_rejects_a_stale_status_without_requeuing_the_finished_attempt(svc, tmp_path, monkeypatch):
    original = svc.enqueue('d1', task='solo', times=2)
    route = f'/api/devices/d1/queue/{original["id"]}'
    client = TestClient(create_app(service=svc))
    assert client.patch(route, json={'times': 3, 'expected_status': 'pending'}).status_code == 200
    finish(svc)
    completed = svc.get_queue('d1')
    assert completed[0]['status'] == 'done' and completed[0]['completed'] == 3
    events = []
    monkeypatch.setattr(svc.broadcaster, 'publish', events.append)
    response = client.patch(route, json={'times': 4, 'expected_status': 'pending'})
    assert response.status_code == 409
    assert svc.get_queue('d1') == completed and not events
    assert client.patch(route, json={'times': 4, 'expected_status': 'done'}).status_code == 200
    updated = svc.get_queue('d1')[0]
    assert updated['status'] == 'pending' and updated['times'] == 4
    assert updated['attempt_id'] == '' and updated['completed'] == 0
    assert load_queue_history(tmp_path)[0]['completed'] == 3


def test_claim_announces_persisted_state_and_retries_failed_progress_save(svc, monkeypatch):
    svc.enqueue('d1', task='spirit', times=5)
    save = svc._save_queues_locked
    save_progress = svc._save_queue_progress_locked
    saves = []
    checkpoints = []
    events = []
    monkeypatch.setattr(svc.broadcaster, 'publish', events.append)

    def write_state():
        saves.append(1)
        if len(saves) == 1:
            raise OSError('disk full')
        return save()

    def write_progress(device_id, item):
        checkpoints.append(1)
        if len(checkpoints) == 1:
            raise OSError('disk full')
        return save_progress(device_id, item)

    monkeypatch.setattr(svc, '_save_queues_locked', write_state)
    monkeypatch.setattr(svc, '_save_queue_progress_locked', write_progress)
    with pytest.raises(OSError):
        svc._pop_next_pending('d1')
    assert svc.get_queue('d1')[0]['status'] == 'pending'
    assert read_json(svc._queues_path, {})['queues']['d1'] == svc.get_queue('d1')

    claim = svc._pop_next_pending('d1')
    svc._handle_item_updated('d1', claim)
    assert len(saves) == 2
    assert events[-1]['items'] == svc.get_queue('d1')

    claim.completed = 1
    with pytest.raises(OSError):
        svc._handle_item_updated('d1', claim)
    assert len(events) == 1 and svc.get_queue('d1')[0]['completed'] == 0
    svc._handle_item_updated('d1', claim)
    assert svc.get_queue('d1') == events[-1]['items']
    assert svc.get_queue('d1')[0]['completed'] == 1 and len(saves) == 2


def test_finite_replay_order_counts_and_history(svc, tmp_path):
    a = svc.enqueue('d1', task='solo', times=7)
    b = svc.enqueue('d1', task='mail', times=1)
    svc.repeat_queue('d1', [b['id'], a['id']], rounds=3)
    completed = [finish(svc) for _ in range(6)]
    assert [(q.task, q.times) for q in completed] == [('mail', 1), ('solo', 7)] * 3
    assert svc._pop_next_pending('d1') is None
    assert not svc._plan_runs
    assert len(svc.get_queue('d1')) == 2
    assert len(load_queue_history(tmp_path)) == 6


def test_continuous_loop_is_bounded_and_finish_round_survives_worker_updates(svc):
    a = svc.enqueue('d1', task='solo', times=1)
    svc.repeat_queue('d1', [a['id']], rounds=0)
    for _ in range(12):
        finish(svc)
        assert len(svc.get_queue('d1')) == 1
    current = svc._pop_next_pending('d1')
    assert current.round == 13 and current.rounds == 0
    svc.end_queue_loops('d1')
    svc._handle_item_updated('d1', current)
    assert svc.get_queue('d1')[0]['rounds'] == 13
    current.status = 'done'
    svc._handle_item_finished('d1', current)
    assert svc._pop_next_pending('d1') is None


@pytest.mark.parametrize('operation', ['stop_device', 'stop_all', 'clear_queue'])
def test_stop_between_tasks_cancels_future_loop_rounds(svc, operation):
    a = svc.enqueue('d1', task='solo', times=1)
    svc.repeat_queue('d1', [a['id']], rounds=0)
    if operation == 'stop_all':
        svc.stop_all()
    else:
        getattr(svc, operation)('d1')
    assert not svc._plan_runs


def test_failure_ends_loop_and_manual_rerun_detaches_old_group(svc, tmp_path):
    a = svc.enqueue('d1', task='solo', times=7)
    svc.repeat_queue('d1', [a['id']], rounds=0)
    failed = finish(svc, 'failed')
    assert not svc._plan_runs
    queue = svc.retry_queue_item('d1', failed.id)
    assert queue[0]['group_id'] == '' and queue[0]['rounds'] == 0
    assert queue[0]['completed'] == 0 and queue[0]['attempt_id'] == ''
    svc._handle_item_updated('d1', failed)
    assert svc.get_queue('d1')[0]['status'] == 'pending'
    completed = finish(svc)
    svc.retry_queue_item('d1', completed.id)
    finish(svc)
    assert len(load_queue_history(tmp_path)) == 3


@pytest.mark.parametrize('operation', ['edit', 'repeat', 'retry', 'end', 'remaining'])
def test_failed_persistence_rolls_back_changes(svc, monkeypatch, operation):
    a = svc.enqueue('d1', task='solo', times=2)
    if operation == 'retry':
        finish(svc)
    elif operation == 'remaining':
        source = svc._pop_next_pending('d1')
        source.status, source.completed, source.progress_target = 'failed', 1, 2
        svc._handle_item_finished('d1', source)
    elif operation == 'end':
        svc.repeat_queue('d1', [a['id']], rounds=0)
    before, runs = svc.get_queue('d1'), deepcopy(svc._plan_runs)
    def broken_save():
        raise OSError('disk full')
    monkeypatch.setattr(svc, '_save_queues_locked', broken_save)
    with pytest.raises(OSError, match='disk full'):
        if operation == 'edit':
            svc.update_queue_item('d1', a['id'], {'times': 3})
        elif operation == 'repeat':
            svc.repeat_queue('d1', [a['id']], rounds=3)
        elif operation == 'retry':
            svc.retry_queue_item('d1', a['id'])
        elif operation == 'remaining':
            svc.queue_remaining('d1', source.id, source.attempt_id)
        else:
            svc.end_queue_loops('d1')
    assert svc.get_queue('d1') == before and svc._plan_runs == runs
    monkeypatch.undo()


def test_repeat_rejects_stale_duplicate_or_active_selections(svc):
    a = svc.enqueue('d1', task='solo', times=1)
    for ids, rounds in [([], 1), ([a['id'], a['id']], 1), (['missing'], 1), ([a['id']], -1),
                        ([a['id']], True), ([a['id']], 2.5)]:
        with pytest.raises(ValueError):
            svc.repeat_queue('d1', ids, rounds=rounds)
    svc._pop_next_pending('d1')
    with pytest.raises(ValueError, match='停止'):
        svc.repeat_queue('d1', [a['id']], rounds=2)


def test_http_edit_repeat_finish_and_rerun(svc):
    with TestClient(create_app(service=svc), base_url='http://127.0.0.1') as client:
        a = svc.enqueue('d1', task='solo', times=1)
        base = '/api/devices/d1/queue'
        response = client.patch(f'{base}/{a["id"]}', json={'times': 30})
        assert response.status_code == 200 and response.json()['items'][0]['times'] == 30
        response = client.post(f'{base}/repeat', json={'item_ids': [a['id']], 'rounds': 0})
        assert response.status_code == 200 and response.json()['items'][0]['rounds'] == 0
        assert client.post(f'{base}/end-loops').status_code == 200
        done = finish(svc)
        response = client.post(f'{base}/{done.id}/retry')
        assert response.status_code == 200 and response.json()['items'][0]['status'] == 'pending'


def test_queue_remaining_preserves_the_partial_result_and_adds_only_one_copy(svc, tmp_path):
    options = {'chapter': 28, 'start_wait_seconds': 5, 'team_preset': '日常/探索'}
    effective_options = {**options, 'difficulty_mode': 'hard', 'stop_when_tickets_full': True}
    source = svc.enqueue('d1', task='exploration', times=4, options=options)
    failed = svc._pop_next_pending('d1')
    failed.status, failed.completed, failed.progress_target = 'failed', 1, 2
    failed.options.update(rest_s=7)
    failed.run_parameters = {'times': 4, 'options': effective_options}
    failed.error = '探索点击首领后 5 秒内未确认入战'
    svc._handle_item_finished('d1', failed)
    waiting = svc.enqueue('d1', task='mail')
    original, existing = svc.get_queue('d1')
    history = load_queue_history(tmp_path)
    assert history[0]['completed'] == 1
    path = f'/api/devices/d1/queue/{source["id"]}/remaining'
    with TestClient(create_app(service=svc), base_url='http://127.0.0.1') as client:
        assert client.post(path, json={'result_id': 'another-attempt'}).status_code == 409
        payload = {'result_id': failed.attempt_id, 'times': 100}
        first = client.post(path, json=payload)
        second = client.post(path, json=payload)
        assert first.status_code == second.status_code == 200
        added = first.json()['item']
        assert second.json()['item'] == added
    assert added['times'] == 1 and added['completed'] == 0 and added['status'] == 'pending'
    assert added['id'] != failed.id and not added['run_id'] and not added['group_id']
    assert added['options'] == effective_options
    assert svc.get_queue('d1') == [original, existing, added]
    assert existing['id'] == waiting['id'] and load_queue_history(tmp_path) == history
    assert svc.pool.get('d1').status_snapshot()['state'] == 'idle'
    restarted = ConsoleService(tmp_path, start_scheduler=False)
    try:
        assert restarted.queue_remaining('d1', failed.id, failed.attempt_id) == added
        assert restarted.get_queue('d1') == [original, existing, added]
    finally:
        restarted.close()


@pytest.mark.parametrize(('task', 'status', 'times', 'completed', 'remaining'), [
    ('exploration', 'cancelled', 4, 2, 2), ('exploration', 'failed', None, 1, None),
    ('exploration', 'failed', 5, 5, None), ('exploration', 'failed', 5, 0, None),
    ('exploration', 'done', 5, 2, None), ('personal', 'failed', 5, 2, None),
    ('team', 'failed', 5, 2, None),
])
def test_queue_remaining_checks_legacy_results_and_task_count_semantics(svc, task, status, times, completed, remaining):
    source = QueueItem('older', task=task, status=status, times=times, completed=completed,
                       finished_at='2026-11-19T23:00:00+07:00')
    svc._queues['d1'] = [source]
    if remaining is None:
        with pytest.raises(ValueError, match='剩余次数'):
            svc.queue_remaining('d1', source.id, source.finished_at)
        assert svc.get_queue('d1') == [source.to_dict()]
    else:
        result = svc.queue_remaining('d1', source.id, source.finished_at)
        assert result['times'] == remaining


@pytest.mark.parametrize(('status', 'reason', 'goal_met', 'remaining'), [
    ('skipped', 'skipped by user', False, 2),
    ('skipped', 'no slot', False, None),
    ('cancelled', 'stopped by user', True, None),
])
def test_queue_remaining_only_resumes_incomplete_user_skips(svc, status, reason, goal_met, remaining):
    saved = {'search_mode': 'normal', 'stop_target': '火灵', 'team_preset': '契灵/探查'}
    source = QueueItem('partial', task='investigation', status=status, completed=1, error=reason,
                       result={'details': {'goal_met': goal_met}}, attempt_id='attempt-1',
                       run_parameters={'times': 3, 'options': saved})
    svc._queues['d1'] = [source]
    if remaining is None:
        with pytest.raises(ValueError, match='剩余次数'):
            svc.queue_remaining('d1', source.id, source.attempt_id)
        assert svc.get_queue('d1') == [source.to_dict()]
    else:
        result = svc.queue_remaining('d1', source.id, source.attempt_id)
        assert result['times'] == remaining and result['options'] == saved


def test_worker_executes_edited_counts_in_each_round(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import build_service, SAFE
    from yys.console.config_store import save_raw_toml

    executed = []
    def register(app, settings, overrides=None):
        times = (overrides or {}).get('solo', {}).get('times', settings.solo.times)
        def tick(_tick):
            executed.append(times)
            return TaskResult.DONE
        return {'solo': (app.task('solo', tick), SimpleNamespace(completed=times, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    try:
        save_raw_toml(tmp_path / 'config.toml', SAFE, confirmed=True)
        first = service.enqueue('d1', task='solo', times=1)
        second = service.enqueue('d1', task='solo', times=2)
        service.update_queue_item('d1', first['id'], {'times': 30})
        service.repeat_queue('d1', [first['id'], second['id']], rounds=3)
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [30, 2, 30, 2, 30, 2]
        assert all(q['status'] == 'done' for q in service.get_queue('d1'))
    finally:
        service.close()


def test_worker_receives_saved_barrier_priorities_from_queue_plan_and_schedule(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import build_service, SAFE
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    executed = []

    def register(app, settings, overrides=None):
        def tick(_tick):
            executed.append(settings.barrier_card.card_types)
            return TaskResult.DONE
        return {'barrier_card': (app.task('放置结界卡', tick), SimpleNamespace(completed=1, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    try:
        save_raw_toml(tmp_path / 'config.toml', SAFE + '\n[barrier_card]\ncard_types = ["太鼓", "斗鱼"]\n', confirmed=True)
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            available = next(task['card_types'] for task in client.get('/api/tasks').json()['tasks']
                             if task['key'] == 'barrier_card')
            assert available == ['太鼓', '斗鱼', '伞室内', '太阴符咒', '特殊变异']
            base = '/api/devices/d1/queue'
            for invalid in ([], ['太鼓', '太鼓'], ['太鼓', '不存在'], '太鼓'):
                response = client.post(base, json={'task': 'barrier_card', 'options': {'card_types': invalid}})
                assert response.status_code == 400
            assert service.get_queue('d1') == []
            initial = {'card_types': ['斗鱼', '太鼓']}
            added = client.post(base, json={'task': 'barrier_card', 'times': 1, 'options': initial})
            added.raise_for_status()
            item = added.json()['item']
            assert item['options'] == initial
            updated = {'card_types': ['伞室内', '斗鱼']}
            response = client.patch(f'{base}/{item["id"]}', json={'options': updated})
            assert response.json()['items'][0]['options'] == updated

        preset = service.save_preset('自选卡种', [{'task': 'barrier_card', 'times': 1, 'options': initial}])
        service.apply_preset('d1', preset['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'barrier_card',
                                        'options': {'card_types': ['特殊变异', '太阴符咒']},
                                        'auto_start': False, 'cut_in': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'barrier-schedule-test')
        service.enqueue('d1', task='barrier_card', times=1)
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [('伞室内', '斗鱼'), ('斗鱼', '太鼓'), ('特殊变异', '太阴符咒'), ('太鼓', '斗鱼')]
    finally:
        service.close()


def test_worker_receives_foster_scan_options_from_queue_plan_and_schedule(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    executed = []

    def register(app, settings, overrides=None):
        def tick(_tick):
            opts = settings.foster
            executed.append((opts.strategy, opts.max_pages, opts.search_scope))
            return TaskResult.DONE

        return {'foster': (app.task('寄养', tick), SimpleNamespace(completed=1, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    profile = SAFE + '\n[foster]\nstrategy = "all_cards"\nmax_pages = 7\nsearch_scope = "friends"\n'
    try:
        save_raw_toml(tmp_path / 'config.toml', profile, confirmed=True)
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            task = next(row for row in client.get('/api/tasks').json()['tasks'] if row['key'] == 'foster')
            assert not task['takes_times']
            assert 'mode' not in task['challenge_options']
            assert 'visible_when' not in task['challenge_options']['search_scope']
            assert task['challenge_options']['max_pages']['values'] == list(range(1, 11))
            assert task['challenge_options']['search_scope']['values'] == ['all', 'friends', 'cross_region']
            defaults = client.get('/api/devices/d1/task-defaults').json()['defaults']
            assert defaults['foster']['search_scope'] == 'friends' and 'mode' not in defaults['foster']
            path = '/api/devices/d1/queue'
            for bad in ({'max_pages': 0}, {'max_pages': 11}, {'max_pages': True}, {'strategy': 'taiko'},
                        {'search_scope': 'guild'}, {'search_scope': ['friends']}, {'search_scope': True}, {'mode': 'place'}):
                assert client.post(path, json={'task': 'foster', 'options': bad}).status_code == 400
            assert client.post(path, json={'task': 'mail', 'options': {'max_pages': 5}}).status_code == 400
            options = {'strategy': 'taiko_required', 'max_pages': 2, 'search_scope': 'cross_region'}
            added = client.post(path, json={'task': 'foster', 'options': options})
            added.raise_for_status()
            assert added.json()['item']['options'] == options

        preset = service.save_preset('寄养偏好', [
            {'task': 'foster', 'options': {'strategy': 'douyu_required', 'search_scope': 'all'}},
        ])
        service.apply_preset('d1', preset['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'foster',
                                        'options': {'max_pages': 1, 'search_scope': 'cross_region'},
                                        'auto_start': False, 'cut_in': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'foster-scan-test')
        service.enqueue('d1', task='foster')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [
            ('taiko_required', 2, 'cross_region'), ('douyu_required', 7, 'all'),
            ('all_cards', 1, 'cross_region'), ('all_cards', 7, 'friends'),
        ]
        assert (tmp_path / 'config.toml').read_text(encoding='utf8') == profile
    finally:
        service.close()


def test_weekly_shop_merchandise_selection_reaches_the_worker(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    executed = []

    def register(app, settings, overrides=None):
        def tick(_tick):
            shop = settings.weekly_shop
            executed.append([(page, shop.products_for(page)) for page in shop.selected_pages])
            return TaskResult.DONE

        return {'weekly_shop': (app.task('每周商店购买', tick), SimpleNamespace(completed=1, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    profile = SAFE + '\n[weekly_shop]\nshelf = "友情页"\nproducts = ["友情页/奉为达摩"]\n'
    try:
        save_raw_toml(tmp_path / 'config.toml', profile, confirmed=True)
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            path = '/api/devices/d1/queue'
            task = next(row for row in client.get('/api/tasks').json()['tasks'] if row['key'] == 'weekly_shop')
            assert task['name'] == '每周商店购买'
            assert '勾选的商品' in task['summary']
            assert all('仅预览库存' not in task[field] for field in ('summary', 'stop_when', 'notes'))
            assert set(task['challenge_options']) == {'selected_products'}
            assert task['challenge_options']['selected_products']['group_labels'] == {
                '勋章': '杂货铺·勋章', '功勋商店': '阴阳寮·功勋商店',
            }
            groups = task['challenge_options']['selected_products']['groups']
            assert '友情页/奉为达摩' in groups['友情页'] and '勋章/奉为达摩' in groups['勋章']
            defaults = client.get('/api/devices/d1/task-defaults').json()['defaults']
            assert defaults['weekly_shop']['selected_products'] == ['友情页/奉为达摩']
            for invalid in ([], [False], ['火灵'], ['勋章/奉为达摩', '勋章/奉为达摩'], ['all', '勋章/奉为达摩']):
                assert client.post(path, json={'task': 'weekly_shop', 'options': {'selected_products': invalid}}).status_code == 400
            selected = {'selected_products': ['勋章/奉为达摩', '友情页/奉为达摩']}
            response = client.post(path, json={'task': 'weekly_shop', 'options': selected})
            response.raise_for_status()
            assert response.json()['item']['options'] == selected

        options = {'selected_products': ['功勋商店/功勋_功勋礼包']}
        plan = service.save_preset('功勋礼包', [{'task': 'weekly_shop', 'options': options}])
        service.apply_preset('d1', plan['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'weekly_shop',
                                        'options': {'selected_products': ['特殊/御灵门票']}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'shopping-test')
        service.enqueue('d1', task='weekly_shop', options={'shelf': '特殊', 'products': ['all']})
        service.enqueue('d1', task='weekly_shop', options={'products': ['all']})
        service.enqueue('d1', task='weekly_shop')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [
            [('勋章', ('奉为达摩',)), ('友情页', ('奉为达摩',))],
            [('功勋商店', ('功勋_功勋礼包',))],
            [('特殊', ('御灵门票',))],
            [('特殊', ('御灵门票',))],
            [('友情页', ('奉为达摩',))],
            [('友情页', ('奉为达摩',))],
        ]
        assert (tmp_path / 'config.toml').read_text(encoding='utf8') == profile
    finally:
        service.close()


def test_saved_battle_defaults_are_read_by_a_queue_run(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import build_service

    executed = []

    def register(app, settings, overrides=None):
        def tick(_tick):
            spirit = settings.spirit
            executed.append((spirit.times, spirit.difficulty, spirit.start_wait_seconds))
            return TaskResult.DONE

        return {'spirit': (app.task('御灵', tick), SimpleNamespace(completed=1, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    try:
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            tasks = {task['key']: task for task in client.get('/api/tasks').json()['tasks']}
            assert 'role' in tasks['team']['device_options'] and 'role' not in tasks['team']['challenge_options']
            assert 'mode' in tasks['qiling']['device_options'] and 'mode' not in tasks['qiling']['challenge_options']
            assert set(tasks['qiling']['device_options']) >= set(tasks['qiling']['challenge_options'])
            patch = {
                'spirit': {'times': 8, 'difficulty': 2, 'start_wait_seconds': 15},
                'qiling': {'mode': 'member', 'target_policy': 'search', 'teammate_wait_seconds': 30},
            }
            response = client.post('/api/config', json={'device_id': 'd1', 'patch': patch, 'confirmed': True})
            response.raise_for_status()
            assert response.json()['saved']
            settings = client.get('/api/config', params={'device_id': 'd1'}).json()['settings']
            assert all(settings['spirit'][key] == value for key, value in patch['spirit'].items())
            defaults = client.get('/api/devices/d1/task-defaults').json()['defaults']
            assert defaults['spirit']['difficulty'] == 2
            assert defaults['qiling']['mode'] == 'member'
            assert defaults['qiling']['teammate_wait_seconds'] == 30

        service.enqueue('d1', task='spirit')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [(8, 2, 15)]
    finally:
        service.close()


def test_exploration_ticket_limit_override_reaches_the_worker(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    executed = []

    def register(app, settings, overrides=None):
        def tick(_tick):
            executed.append((settings.exploration.stop_when_tickets_full, settings.exploration.start_wait_seconds))
            return TaskResult.DONE

        return {'exploration': (app.task('探索', tick), SimpleNamespace(completed=1, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    profile = SAFE + '\n[exploration]\nstop_when_tickets_full = true\nstart_wait_seconds = 30\n'
    override = {'stop_when_tickets_full': False, 'start_wait_seconds': 5}
    try:
        save_raw_toml(tmp_path / 'config.toml', profile, confirmed=True)
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            defaults = client.get('/api/devices/d1/task-defaults').json()['defaults']
            assert defaults['exploration']['stop_when_tickets_full'] is True
            assert defaults['exploration']['start_wait_seconds'] == 30
            task = next(row for row in client.get('/api/tasks').json()['tasks'] if row['key'] == 'exploration')
            assert task['challenge_options']['stop_when_tickets_full']['values'] == [False, True]
            assert task['challenge_options']['start_wait_seconds']['values'] == [0, 5, 10, 15, 30, 60]
            path = '/api/devices/d1/queue'
            assert client.post(path, json={'task': 'exploration', 'options': {'stop_when_tickets_full': 0}}).status_code == 400
            for invalid in (True, -1, 4, '5'):
                assert client.post(path, json={'task': 'exploration', 'options': {'start_wait_seconds': invalid}}).status_code == 400
            added = client.post(path, json={'task': 'exploration', 'options': override})
            added.raise_for_status()
            assert added.json()['item']['options'] == override

        plan = service.save_preset('继续探索', [{'task': 'exploration', 'options': {**override, 'start_wait_seconds': 10}}])
        service.apply_preset('d1', plan['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'exploration',
                                        'options': {**override, 'start_wait_seconds': 0}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'exploration-ticket-test')
        service.enqueue('d1', task='exploration')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [(False, 5), (False, 10), (False, 0), (True, 30)]
        assert (tmp_path / 'config.toml').read_text(encoding='utf8') == profile
    finally:
        service.close()


def test_single_player_entry_wait_reaches_the_worker(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    supported = ('solo', 'sougenbi', 'spirit', 'awakening', 'secret', 'hero_experience', 'hero_skill')
    executed = []

    def register(app, settings, overrides=None):
        def register_one(task):
            def tick(_tick):
                executed.append((task, getattr(settings, task).start_wait_seconds))
                return TaskResult.DONE

            return app.task(task, tick), SimpleNamespace(completed=1, result=None)

        return {task: register_one(task) for task in supported}

    service = build_service(tmp_path, monkeypatch, register=register)
    profile = SAFE + '\n[awakening]\nstart_wait_seconds=15\n[hero_skill]\nstart_wait_seconds=30\n'
    try:
        save_raw_toml(tmp_path / 'config.toml', profile, confirmed=True)
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            tasks = {row['key']: row for row in client.get('/api/tasks').json()['tasks']}
            for task in supported:
                assert tasks[task]['challenge_options']['start_wait_seconds']['values'] == [0, 5, 10, 15, 30, 60]
            assert tasks['secret']['challenge_options']['start_wait_seconds']['value_labels']['0'] == '沿用任务重试策略'
            assert 'start_wait_seconds' not in tasks['team']['challenge_options']
            defaults = client.get('/api/devices/d1/task-defaults').json()['defaults']
            assert defaults['awakening']['start_wait_seconds'] == 15 and defaults['solo']['start_wait_seconds'] == 0
            assert defaults['hero_skill']['start_wait_seconds'] == 30 and defaults['secret']['start_wait_seconds'] == 0
            path = '/api/devices/d1/queue'
            for invalid in (True, -1, '5'):
                assert client.post(path, json={'task': 'solo', 'options': {'start_wait_seconds': invalid}}).status_code == 400
            added = client.post(path, json={'task': 'solo', 'options': {'start_wait_seconds': 5}})
            added.raise_for_status()
            client.post(path, json={'task': 'secret', 'options': {'start_wait_seconds': 10}}).raise_for_status()

        plan = service.save_preset('单人副本入战等待', [
            {'task': 'sougenbi', 'options': {'start_wait_seconds': 30}},
            {'task': 'hero_experience', 'options': {'start_wait_seconds': 60}},
        ])
        service.apply_preset('d1', plan['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'spirit',
                                        'options': {'start_wait_seconds': 10}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'entry-wait-test')
        hero_rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'hero_skill',
                                             'options': {'start_wait_seconds': 5}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(hero_rule), 'hero-entry-wait-test')
        service.enqueue('d1', task='awakening')
        service.enqueue('d1', task='hero_skill')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [('solo', 5), ('secret', 10), ('sougenbi', 30), ('hero_experience', 60),
                            ('spirit', 10), ('hero_skill', 5), ('awakening', 15), ('hero_skill', 30)]
        assert (tmp_path / 'config.toml').read_text(encoding='utf8') == profile
    finally:
        service.close()


def test_worker_receives_raid_attack_limits_from_queue_plan_and_schedule(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    executed = []

    def register(app, settings, overrides=None):
        def build(key):
            def tick(_tick):
                executed.append((key, getattr(settings, key).attack_limit))
                return TaskResult.DONE
            return app.task(key, tick), SimpleNamespace(completed=1, result=None)
        return {key: build(key) for key in ('personal', 'guild')}

    service = build_service(tmp_path, monkeypatch, register=register)
    try:
        profile = SAFE + '\n[personal]\nstrategy="off"\nmax_attacks=9\nattack_limit=4\n'
        save_raw_toml(tmp_path / 'config.toml', profile, confirmed=True)
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            tasks = {entry['key']: entry for entry in client.get('/api/tasks').json()['tasks']}
            for key in ('personal', 'guild'):
                assert tasks[key]['challenge_options']['attack_limit']['values'] == list(range(31))
            queue = '/api/devices/d1/queue'
            for invalid in (-1, 31, False, '1'):
                assert client.post(queue, json={'task': 'personal', 'options': {'attack_limit': invalid}}).status_code == 400
            response = client.post(queue, json={'task': 'personal', 'times': 2, 'options': {'attack_limit': 1}})
            response.raise_for_status()
            assert response.json()['item']['options'] == {'attack_limit': 1}

        plan = service.save_preset('突破限额', [{'task': 'personal', 'options': {'attack_limit': 0}}])
        service.apply_preset('d1', plan['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'guild',
                                        'options': {'attack_limit': 3}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'raid-limit-test')
        service.enqueue('d1', task='personal')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [('personal', 1), ('personal', 0), ('guild', 3), ('personal', 4)]
    finally:
        service.close()


def test_worker_receives_team_preset_from_queue_plan_and_schedule(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    selected = []

    def register(app, settings, overrides=None):
        def tick(_tick):
            config = settings.awakening
            selected.append((config.difficulty, config.preset_enabled, config.preset))
            return TaskResult.DONE
        return {'awakening': (app.task('觉醒', tick), SimpleNamespace(completed=1, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    config = tmp_path / 'config.toml'
    default_name = '日常/觉醒5s'
    profile = SAFE + f'\n[awakening]\ndifficulty = 10\npreset_enabled = true\npreset = "{default_name}"\n'
    try:
        save_raw_toml(config, profile, confirmed=True)
        path = '/api/devices/d1/queue'
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            for override in (True, None, 2, '', '1-5', '日常/'):
                response = client.post(path, json={'task': 'awakening', 'options': {'team_preset': override}})
                assert response.status_code == 400
            assert client.post(path, json={'task': 'hyakki', 'options': {'team_preset': '1-2'}}).status_code == 400
            response = client.post(path, json={'task': 'awakening', 'times': 1,
                                               'options': {'team_preset': '1-2', 'difficulty': 2}})
            response.raise_for_status()
            assert response.json()['item']['options'] == {'team_preset': '1-2', 'difficulty': 2}

        inherited = service.enqueue('d1', task='awakening', times=1, options={'team_preset': '8-4'})
        edited = service.update_queue_item('d1', inherited['id'], {'options': {}})
        assert next(item for item in edited if item['id'] == inherited['id'])['options'] == {}
        plan = service.save_preset('选指定阵容', [
            {'task': 'awakening', 'times': 1, 'options': {'team_preset': '日常/【地鬼】/【悬赏】'}},
        ])
        service.apply_preset('d1', plan['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'awakening',
                                        'times': 1, 'options': {'team_preset': False}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'team-preset-schedule')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert selected == [(2, True, '1-2'), (10, True, default_name),
                            (10, True, '日常/【地鬼】/【悬赏】'), (10, False, default_name)]
        assert config.read_text(encoding='utf-8') == profile
    finally:
        service.close()


def test_team_preset_override_checks_the_effective_profile_before_connecting(tmp_path, monkeypatch):
    from tests.test_console_control_races import SAFE, build_service

    service = build_service(tmp_path, monkeypatch, register=lambda *args, **kwargs: pytest.fail('connected before approval'))
    try:
        (tmp_path / 'config.toml').write_text(SAFE, encoding='utf-8')
        service.enqueue('d1', task='awakening', times=1, options={'team_preset': '1-1'})
        service.start_device('d1')
        service.pool.get('d1').join(5)
        item, = service.get_queue('d1')
        assert item['status'] == 'failed'
        assert 'confirmation required' in item['error'] and 'awakening.preset_enabled' in item['error']
    finally:
        service.close()


def test_finished_run_keeps_the_options_resolved_at_start(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml

    runs = []

    def register(app, settings, overrides=None):
        config = replace(settings.awakening, **(overrides or {}).get('awakening', {}))

        def tick(_):
            runs.append((config.kirin, config.difficulty, config.times, config.preset))
            return TaskResult.DONE

        return {'awakening': (app.task('单人觉醒', tick), SimpleNamespace(completed=1, result=None))}

    service = build_service(tmp_path, monkeypatch, register=register)
    profile = tmp_path / 'config.toml'

    def write_defaults(kirin, difficulty, times, preset):
        save_raw_toml(profile, SAFE + f'\n[awakening]\nkirin="{kirin}"\ndifficulty={difficulty}\n'
                                      f'times={times}\nstart_wait_seconds=5\npreset_enabled=true\npreset="{preset}"\n',
                      confirmed=True)

    try:
        write_defaults('火麒麟', 8, 9, '日常/火麒麟')
        service.enqueue('d1', task='awakening', options={'difficulty': 3})
        assert service.get_queue('d1')[0]['run_parameters'] is None
        write_defaults('水麒麟', 10, 4, '日常/觉醒')
        service.start_device('d1')
        service.pool.get('d1').join(5)
        original, = service.get_queue('d1')
        parameters = {'times': 4, 'options': {'kirin': '水麒麟', 'difficulty': 3,
                                               'start_wait_seconds': 5, 'team_preset': '日常/觉醒'}}
        assert original['status'] == 'done' and original['run_parameters'] == parameters
        assert original['times'] is None and original['options'] == {'difficulty': 3}

        write_defaults('雷麒麟', 9, 12, '日常/雷麒麟')
        assert service.get_task_defaults('d1')['awakening']['kirin'] == '雷麒麟'
        assert load_queue_history(tmp_path)[0]['run_parameters'] == parameters
        service.enqueue('d1', task='awakening', **parameters)
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert runs == [('水麒麟', 3, 4, '日常/觉醒')] * 2
        assert all(row['run_parameters'] == parameters for row in service.get_queue('d1'))
    finally:
        service.close()


def test_worker_receives_dungeon_choices_from_queue_plan_and_schedule(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maaplus import TaskResult
    from tests.test_console_control_races import SAFE, build_service
    from yys.console.config_store import save_raw_toml
    from yys.console.models import ScheduleRule

    executed = []

    def register(app, settings, overrides=None):
        def build(key, choices):
            def tick(_tick):
                executed.append((key, *choices))
                return TaskResult.DONE
            return app.task(key, tick), SimpleNamespace(completed=1, result=None)

        return {'awakening': build('awakening', (settings.awakening.kirin, settings.awakening.difficulty)),
                'sougenbi': build('sougenbi', (settings.sougenbi.formation,)),
                'spirit': build('spirit', (settings.spirit.boss, settings.spirit.difficulty)),
                'exploration': build('exploration', (settings.exploration.chapter, settings.exploration.difficulty_mode,
                                                     settings.exploration.fodder, settings.exploration.fodder_limit)),
                'solo': build('solo', (settings.solo.soul_stage,)),
                'team': build('team', (settings.team.dungeon, settings.team.teammate_wait_seconds)),
                'digui': build('digui', (settings.digui.normal_level, settings.digui.extreme, settings.digui.hot_rank,
                                         settings.digui.start_wait_seconds)),
                'secret': build('secret', (settings.secret.dungeon, settings.secret.floor)),
                'qiling': build('qiling', (settings.qiling.target,)),
                'investigation': build('investigation', (settings.investigation.search_mode, settings.investigation.stop_target)),
                'hyakki': build('hyakki', (settings.hyakki.ghost_position, settings.hyakki.beans_per_throw)),
                'bounty': build('bounty', (settings.bounty.mode, settings.bounty.times, settings.bounty.route)),
                'hero_experience': build('hero_experience', (settings.hero_experience.experience_mode,)),
                'hero_skill': build('hero_skill', (settings.hero_skill.stage_limit,)),
                'liudao': build('liudao', (settings.liudao.low_rating_limit,)),
                'liudao_jue': build('liudao_jue', (settings.liudao_jue.low_rating_limit,))}

    service = build_service(tmp_path, monkeypatch, register=register)
    try:
        profile = (SAFE + '\n[awakening]\nkirin = "雷麒麟"\ndifficulty = 8\n[spirit]\nboss = "暗孔雀"'
                   '\n[solo]\nsoul_stage = "第7层"\n[digui]\nnormal_level = 11\nextreme = true\nhot_rank = 2\nstart_wait_seconds = 15'
                   '\n[exploration]\ndifficulty_mode = "normal"\n[investigation]\nsearch_mode = "normal"\nstop_target = "镇墓兽"'
                   '\n[hyakki]\nghost_position = "left"\nbeans_per_throw = 5\n[bounty]\nroute = "fragment"\n')
        save_raw_toml(tmp_path / 'config.toml', profile, confirmed=True)
        with TestClient(create_app(service=service), base_url='http://127.0.0.1') as client:
            catalog = {task['key']: task for task in client.get('/api/tasks').json()['tasks']}
            assert catalog['awakening']['supports_team_preset'] and catalog['hero_skill']['supports_team_preset']
            assert catalog['team']['supports_team_preset']
            from yys.dungeon_choices import BOUNTY_ROUTES, INVESTIGATION_STOP_TARGETS, QILING_TARGETS, TEAM_DUNGEONS
            assert catalog['team']['challenge_options']['dungeon']['values'] == list(TEAM_DUNGEONS)
            assert catalog['team']['challenge_options']['teammate_wait_seconds']['values'] == [15, 30, 60, 90, 120]
            assert catalog['awakening']['challenge_options']['difficulty']['values'] == list(range(11))
            assert catalog['awakening']['challenge_options']['difficulty']['value_labels']['0'] == '沿用当前层数'
            assert catalog['awakening']['times_label'] == '目标觉醒胜场'
            assert catalog['sougenbi']['challenge_options']['formation']['values'] == ['贪之阵', '嗔之阵', '痴之阵']
            assert catalog['spirit']['challenge_options']['boss']['values'] == ['暗神龙', '暗白藏主', '暗黑豹', '暗孔雀']
            assert catalog['spirit']['challenge_options']['difficulty']['values'] == [0, 1, 2, 3]
            assert catalog['spirit']['challenge_options']['difficulty']['value_labels']['0'] == '沿用当前层数'
            assert catalog['exploration']['challenge_options']['chapter']['values'] == list(range(1, 29))
            assert catalog['exploration']['challenge_options']['difficulty_mode']['value_labels'] == {
                'current': '按游戏选择', 'normal': '普通', 'hard': '困难',
            }
            exploration = catalog['exploration']['challenge_options']
            assert exploration['fodder']['values'] == ['off', 'saved', 'n', 'material']
            assert exploration['fodder_limit']['values'] == list(range(1, 51))
            assert exploration['fodder_limit']['visible_when'] == {'field': 'fodder', 'one_of': ['n', 'material']}
            assert catalog['solo']['challenge_options']['soul_stage']['value_labels']['神罚'] == '八岐大蛇 · 神罚'
            assert catalog['digui']['challenge_options']['extreme']['value_labels'] == {'false': '普通', 'true': '极境'}
            assert catalog['digui']['challenge_options']['extreme']['values'] == [False, True]
            assert catalog['digui']['challenge_options']['normal_level']['values'] == list(range(1, 61))
            assert catalog['digui']['challenge_options']['hot_rank']['values'] == list(range(6))
            assert catalog['digui']['challenge_options']['start_wait_seconds']['values'] == [0, 5, 10, 15, 30, 60]
            assert '红叶的羁绊' in catalog['secret']['challenge_options']['dungeon']['values']
            assert '本期竞速' in catalog['secret']['challenge_options']['dungeon']['values']
            assert catalog['secret']['challenge_options']['floor']['values'] == list(range(12))
            assert catalog['qiling']['challenge_options']['target']['values'] == list(QILING_TARGETS)
            assert catalog['investigation']['challenge_options']['search_mode']['values'] == ['current', 'normal', 'fivefold']
            assert catalog['investigation']['challenge_options']['stop_target']['values'] == list(INVESTIGATION_STOP_TARGETS)
            assert catalog['investigation']['times_label'] == '目标探查胜场'
            assert catalog['hyakki']['challenge_options']['ghost_position']['values'] == ['random', 'left', 'center', 'right']
            assert catalog['hyakki']['challenge_options']['beans_per_throw']['values'] == list(range(11))
            assert catalog['hyakki']['times_label'] == '目标百鬼局数'
            assert catalog['bounty']['challenge_options']['mode']['values'] == ['fight', 'claim_only', 'fight_owned']
            assert catalog['bounty']['challenge_options']['route']['values'] == list(BOUNTY_ROUTES)
            exp_mode = catalog['hero_experience']['challenge_options']['experience_mode']
            assert exp_mode['values'] == ['normal', 'fivefold', 'current']
            assert exp_mode['value_labels']['fivefold'] == '五倍（每场 5 勾玉）'
            assert catalog['hero_skill']['challenge_options']['stage_limit']['values'] == list(range(100))
            for key in ('liudao', 'liudao_jue'):
                assert catalog[key]['challenge_options']['low_rating_limit']['values'] == list(range(1, 11))
                assert catalog[key]['times_label'] == '目标「极」评分局数'
            path = '/api/devices/d1/queue'
            for task in ('ultra', 'monthly'):
                assert catalog[task]['challenge_options']['page_title']['max_length'] == 80
                for invalid in (True, ' ', '活动', '福', '活动\n标题', '标题' * 41):
                    assert client.post(path, json={'task': task, 'options': {'page_title': invalid}}).status_code == 400
            for invalid in ({'dungeon': '当前关卡'}, {'teammate_wait_seconds': True}, {'teammate_wait_seconds': 20}):
                assert client.post(path, json={'task': 'team', 'options': invalid}).status_code == 400
            for invalid in ({'difficulty': True}, {'difficulty': '9'}, {'difficulty': 11}, {'difficulty': -1},
                            {'kirin': '冰麒麟'}, {'formation': '贪之阵'}):
                response = client.post(path, json={'task': 'awakening', 'times': 1, 'options': invalid})
                assert response.status_code == 400
            assert client.post(path, json={'task': 'spirit', 'options': {'boss': '火麒麟'}}).status_code == 400
            assert client.post(path, json={'task': 'exploration', 'options': {'chapter': 29}}).status_code == 400
            assert client.post(path, json={'task': 'exploration', 'options': {'difficulty_mode': 2}}).status_code == 400
            assert client.post(path, json={'task': 'exploration', 'options': {'difficulty_mode': 'extreme'}}).status_code == 400
            for options in ({'fodder': 'other'}, {'fodder_limit': True}, {'fodder_limit': 0}, {'fodder_limit': 51}):
                assert client.post(path, json={'task': 'exploration', 'options': options}).status_code == 400
            assert '虚无' in catalog['solo']['challenge_options']['soul_stage']['values']
            assert client.post(path, json={'task': 'qiling', 'options': {'target': '未知契灵'}}).status_code == 400
            for mode in (True, 5, 'boosted'):
                assert client.post(path, json={'task': 'investigation', 'options': {'search_mode': mode}}).status_code == 400
            for target in (False, '未知契灵'):
                assert client.post(path, json={'task': 'investigation', 'options': {'stop_target': target}}).status_code == 400
            for position in (False, 'outside'):
                assert client.post(path, json={'task': 'hyakki', 'options': {'ghost_position': position}}).status_code == 400
            for count in (True, '10', -1, 11):
                assert client.post(path, json={'task': 'hyakki', 'options': {'beans_per_throw': count}}).status_code == 400
            assert client.post(path, json={'task': 'bounty', 'options': {'mode': True}}).status_code == 400
            assert client.post(path, json={'task': 'bounty', 'options': {'route': 'unknown-route'}}).status_code == 400
            assert client.post(path, json={'task': 'hero_experience', 'options': {'experience_mode': 5}}).status_code == 400
            assert client.post(path, json={'task': 'hero_skill', 'options': {'stage_limit': True}}).status_code == 400
            assert client.post(path, json={'task': 'hero_skill', 'options': {'stage': 4}}).status_code == 400
            assert client.post(path, json={'task': 'hero_skill', 'options': {'stage_limit': 100}}).status_code == 400
            for level in (True, '6', 0, 61):
                assert client.post(path, json={'task': 'digui', 'options': {'normal_level': level}}).status_code == 400
            for options in ({'extreme': 0}, {'extreme': 'true'}, {'extreme': True, 'normal_level': 4},
                            {'start_wait_seconds': True}, {'start_wait_seconds': 6}):
                assert client.post(path, json={'task': 'digui', 'options': options}).status_code == 400
            for options in ({'dungeon': '未知秘闻'}, {'floor': 12}, {'floor': True}):
                assert client.post(path, json={'task': 'secret', 'options': options}).status_code == 400
            for limit in (True, '1', 0, 11):
                assert client.post(path, json={'task': 'liudao_jue', 'options': {'low_rating_limit': limit}}).status_code == 400
            assert service.get_queue('d1') == []
            first = client.post(path, json={'task': 'awakening', 'times': 1,
                                            'options': {'kirin': '风麒麟', 'difficulty': 3}})
            first.raise_for_status()
            item_id = first.json()['item']['id']
            updated = client.patch(f'{path}/{item_id}', json={'options': {'difficulty': 9}})
            assert updated.json()['items'][0]['options'] == {'difficulty': 9}

        preset = service.save_preset('副本组合', [
            {'task': 'sougenbi', 'times': 1, 'options': {'formation': '贪之阵'}},
            {'task': 'awakening', 'times': 1, 'options': {'kirin': '水麒麟', 'difficulty': 0}},
            {'task': 'spirit', 'times': 1, 'options': {'boss': '暗黑豹', 'difficulty': 0}},
        ], rounds=2)
        service.apply_preset('d1', preset['id'])
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'sougenbi',
                                        'times': 1, 'options': {'formation': '嗔之阵'}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'sougenbi-schedule-test')
        route = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'exploration',
                                         'times': 1, 'options': {'chapter': 14, 'difficulty_mode': 'hard',
                                                                 'fodder': 'material', 'fodder_limit': 24},
                                         'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(route), 'exploration-schedule-test')
        service.enqueue('d1', task='exploration', times=1, options={'chapter': 1})
        service.enqueue('d1', task='exploration', times=1, options={'chapter': 28, 'difficulty_mode': 'current',
                                                                 'fodder': 'saved'})
        rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'solo',
                                        'times': 1, 'options': {'soul_stage': '神罚'}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'solo-schedule-test')
        service.enqueue('d1', task='solo', times=1)
        service.enqueue('d1', task='solo', times=1, options={'soul_stage': '当前挑战页'})
        service.enqueue('d1', task='solo', times=1, options={'soul_stage': '虚无'})
        service.enqueue('d1', task='qiling', times=1, options={'target': '火灵'})
        contract = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'qiling',
                                            'times': 1, 'options': {'target': '小黑'}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(contract), 'qiling-schedule-test')
        service.enqueue('d1', task='investigation', times=1)
        service.enqueue('d1', task='investigation', times=1, options={'search_mode': 'current', 'stop_target': 'none'})
        hunt = service.save_preset('探查至发现火灵', [
            {'task': 'investigation', 'times': 10, 'options': {'stop_target': '火灵'}},
        ])
        service.apply_preset('d1', hunt['id'])
        probe = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'investigation',
                                         'times': 1, 'options': {'search_mode': 'fivefold', 'stop_target': '小黑'},
                                         'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(probe), 'investigation-schedule-test')
        service.enqueue('d1', task='hyakki', times=1)
        service.enqueue('d1', task='hyakki', times=1, options={'ghost_position': 'random', 'beans_per_throw': 0})
        ghosts = service.save_preset('百鬼夜行中间押注', [
            {'task': 'hyakki', 'times': 1, 'options': {'ghost_position': 'center', 'beans_per_throw': 10}},
        ])
        service.apply_preset('d1', ghosts['id'])
        ghost_schedule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'hyakki',
                                                  'times': 1, 'options': {'ghost_position': 'right', 'beans_per_throw': 1},
                                                  'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(ghost_schedule), 'hyakki-schedule-test')
        service.enqueue('d1', task='bounty', times=2)
        bounty_plan = service.save_preset('仅领取悬赏', [
            {'task': 'bounty', 'times': 1, 'options': {'mode': 'claim_only'}},
        ])
        service.apply_preset('d1', bounty_plan['id'])
        bounty_schedule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'bounty',
                                                   'times': 1, 'options': {'mode': 'fight_owned', 'route': 'auto'}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(bounty_schedule), 'bounty-route-schedule-test')
        service.enqueue('d1', task='bounty', times=3, options={'mode': 'fight_owned', 'route': 'secret'})
        hero_plan = service.save_preset('英杰', [
            {'task': 'hero_experience', 'times': 1, 'options': {'experience_mode': 'fivefold'}},
        ])
        service.apply_preset('d1', hero_plan['id'])
        hero_rule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'hero_skill',
                                             'times': 1, 'options': {'stage_limit': 3}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(hero_rule), 'hero-skill-stage-test')
        service.enqueue('d1', task='digui', times=1)
        service.enqueue('d1', task='digui', times=1, options={'normal_level': 6, 'hot_rank': 0, 'start_wait_seconds': 5})
        service.enqueue('d1', task='digui', times=1, options={'extreme': False})
        extreme = service.save_preset('地域鬼王极境', [
            {'task': 'digui', 'times': 1, 'options': {'extreme': True, 'hot_rank': 4, 'start_wait_seconds': 0}},
        ])
        service.apply_preset('d1', extreme['id'])
        boss = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'digui',
                                        'times': 1, 'options': {'extreme': False, 'normal_level': 17, 'hot_rank': 5,
                                                               'start_wait_seconds': 30},
                                        'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(boss), 'digui-schedule-test')
        service.enqueue('d1', task='secret', times=1, options={'dungeon': '红叶的羁绊', 'floor': 2})
        secret = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'secret',
                                          'times': 1, 'options': {'dungeon': '本期竞速', 'floor': 2}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(secret), 'secret-schedule-test')
        service.enqueue('d1', task='liudao', times=1)
        service.enqueue('d1', task='liudao', times=1, options={'low_rating_limit': 6})
        peacock = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'liudao_jue',
                                           'times': 1, 'options': {'low_rating_limit': 1}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(peacock), 'peacock-schedule-test')
        service.enqueue('d1', task='team', times=1, options={'dungeon': '魂土', 'teammate_wait_seconds': 15})
        team_schedule = service.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'team',
                                                  'times': 1, 'options': {'dungeon': '虚无', 'teammate_wait_seconds': 30},
                                                  'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(team_schedule), 'team-dungeon-schedule-test')
        service.enqueue('d1', task='awakening', times=1)
        service.enqueue('d1', task='spirit', times=1, options={'difficulty': 1})
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [('awakening', '雷麒麟', 9),
                            ('sougenbi', '贪之阵'), ('awakening', '水麒麟', 0), ('spirit', '暗黑豹', 0),
                            ('sougenbi', '贪之阵'), ('awakening', '水麒麟', 0), ('spirit', '暗黑豹', 0),
                            ('sougenbi', '嗔之阵'), ('exploration', 14, 'hard', 'material', 24),
                            ('exploration', 1, 'normal', 'off', 50), ('exploration', 28, 'current', 'saved', 50),
                            ('solo', '神罚'), ('solo', '第7层'),
                            ('solo', '当前挑战页'), ('solo', '虚无'), ('qiling', '火灵'), ('qiling', '小黑'),
                            ('investigation', 'normal', '镇墓兽'), ('investigation', 'current', 'none'),
                            ('investigation', 'normal', '火灵'), ('investigation', 'fivefold', '小黑'),
                            ('hyakki', 'left', 5), ('hyakki', 'random', 0), ('hyakki', 'center', 10), ('hyakki', 'right', 1),
                            ('bounty', 'fight', 2, 'fragment'), ('bounty', 'claim_only', 1, 'fragment'),
                            ('bounty', 'fight_owned', 1, 'auto'), ('bounty', 'fight_owned', 3, 'secret'),
                            ('hero_experience', 'fivefold'), ('hero_skill', 3),
                            ('digui', 11, True, 2, 15), ('digui', 6, False, 0, 5), ('digui', 11, False, 2, 15),
                            ('digui', 11, True, 4, 0), ('digui', 17, False, 5, 30),
                            ('secret', '红叶的羁绊', 2), ('secret', '本期竞速', 2),
                            ('liudao', 3), ('liudao', 6), ('liudao_jue', 1),
                            ('team', '魂土', 15), ('team', '虚无', 30),
                            ('awakening', '雷麒麟', 8), ('spirit', '暗孔雀', 1)]
    finally:
        service.close()
def test_finished_queue_rolls_into_paged_history_and_keeps_remaining_count(tmp_path):
    from yys.console.models import QueueItem
    from tests.test_console_lan_auth import _make_service
    service = _make_service(tmp_path)
    try:
        service.add_device({'id': 'first', 'serial': 'fake-first'})
        service.add_device({'id': 'second', 'serial': 'fake-second'})
        with service._lock:
            service._queues['first'] = [QueueItem(id=f'old-{i}', task='solo', task_name='单人副本', times=7,
                status='failed', completed=3, progress_target=7, attempt_id=f'old-attempt-{i}', error='等待 32 秒超时',
                finished_at=f'2026-12-08T00:00:{i:02d}+08:00') for i in range(21)]
            assert service._archive_old_queue_items_locked('first')
            service._save_queues_locked()
        with TestClient(create_app(service)) as client:
            assert client.get('/api/devices').json()['devices'][0]['queue_length'] == 0
            record, = client.get('/api/history', params={'queue_only': True, 'device_id': 'first', 'task': 'solo',
                                                         'reason': '等待 … 秒超时'}).json()['items']
            assert record['queue_item_id'] == 'old-0'
            route = '/api/devices/first/queue/old-0/remaining'
            first = client.post(route, json={'result_id': record['attempt_id']}).json()['item']
            assert first['times'] == 4
            assert client.post(route, json={'result_id': record['attempt_id']}).json()['item']['id'] == first['id']
            assert client.post(route.replace('first', 'second'), json={'result_id': record['attempt_id']}).status_code == 404
    finally:
        service.close()
