"""Queue editing and replay use the actual durable claim/finish path without a device."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.history import load_queue_history
from yys.console.models import read_json
from yys.console.service import ConsoleService


@pytest.fixture
def svc(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **k: None)
    service.add_device({'id': 'd1', 'serial': 'fake'})
    yield service
    service.close()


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
                                  {'options': {'auto_summon': True}}, {}])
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


@pytest.mark.parametrize('operation', ['edit', 'repeat', 'retry', 'end'])
def test_failed_persistence_rolls_back_changes(svc, monkeypatch, operation):
    a = svc.enqueue('d1', task='solo', times=2)
    if operation == 'retry':
        finish(svc)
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
                                        'options': {'card_types': ['特殊变异', '太阴符咒']}, 'auto_start': False})
        service._handle_schedule_trigger(ScheduleRule.from_dict(rule), 'barrier-schedule-test')
        service.enqueue('d1', task='barrier_card', times=1)
        service.start_device('d1')
        service.pool.get('d1').join(5)
        assert executed == [('伞室内', '斗鱼'), ('斗鱼', '太鼓'), ('特殊变异', '太阴符咒'), ('太鼓', '斗鱼')]
    finally:
        service.close()
