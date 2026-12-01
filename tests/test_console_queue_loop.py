"""Queue loop: finished tasks go back to the end; scheduled tasks run once and go first."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.models import ScheduleRule, read_json
from yys.console.service import ConsoleService


@pytest.fixture
def svc(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    service.add_device({'id': 'd1', 'serial': 'fake'})
    try:
        yield service
    finally:
        service.close()


def finish(svc, status='done', error=''):
    """Claim the next waiting task and end it with `status`, as the worker would."""
    item = svc._pop_next_pending('d1')
    assert item is not None
    item.status, item.error = status, error
    svc._handle_item_finished('d1', item)
    return item


def tasks(svc):
    return [(q['task'], q['status']) for q in svc.get_queue('d1')]


def test_loop_flag_is_saved_with_the_device_and_reported(svc, tmp_path):
    assert svc.list_devices()[0]['queue_loop'] is False
    assert svc.set_queue_loop('d1', True)['queue_loop'] is True
    assert svc.list_devices()[0]['queue_loop'] is True
    saved = read_json(tmp_path / '.maaplus/console/devices.json', {})
    assert saved['devices'][0]['queue_loop'] is True
    with pytest.raises(ValueError):
        svc.set_queue_loop('d1', 'yes')
    with pytest.raises(KeyError):
        svc.set_queue_loop('nope', True)


def test_each_finished_task_goes_back_to_the_end_of_the_queue(svc):
    for key in ('mail', 'agency', 'share'):
        svc.enqueue('d1', task=key)
    svc.set_queue_loop('d1', True)

    first = finish(svc)
    assert tasks(svc) == [('agency', 'pending'), ('share', 'pending'), ('mail', 'pending')]
    assert first.id not in {q['id'] for q in svc.get_queue('d1')}  # a fresh copy, not the old row
    finish(svc, status='skipped', error='skipped by user')
    assert tasks(svc) == [('share', 'pending'), ('mail', 'pending'), ('agency', 'pending')]


def test_the_copy_keeps_the_task_settings(svc):
    svc.enqueue('d1', task='exploration', times=5)
    svc.set_queue_loop('d1', True)
    finish(svc)
    [copy] = svc.get_queue('d1')
    assert (copy['task'], copy['times'], copy['status']) == ('exploration', 5, 'pending')


def test_without_loop_finished_tasks_stay_finished(svc):
    svc.enqueue('d1', task='mail')
    finish(svc)
    assert tasks(svc) == [('mail', 'done')]


def test_a_failure_stops_the_loop_and_is_not_requeued(svc):
    svc.enqueue('d1', task='mail')
    svc.enqueue('d1', task='agency')
    svc.set_queue_loop('d1', True)
    finish(svc, status='failed', error='device offline')
    assert tasks(svc) == [('mail', 'failed'), ('agency', 'pending')]
    assert svc.list_devices()[0]['queue_loop'] is False
    messages = [entry['message'] for entry in svc.query_logs('d1', limit=0)]
    assert any('已关闭队列循环' in m for m in messages)


def test_a_stop_keeps_the_loop_on_and_does_not_requeue(svc):
    svc.enqueue('d1', task='mail')
    svc.set_queue_loop('d1', True)
    finish(svc, status='cancelled', error='stopped by user')
    assert tasks(svc) == [('mail', 'cancelled')]
    assert svc.list_devices()[0]['queue_loop'] is True


def test_turning_the_loop_off_lets_waiting_tasks_finish_once(svc):
    svc.enqueue('d1', task='mail')
    svc.enqueue('d1', task='agency')
    svc.set_queue_loop('d1', True)
    finish(svc)
    svc.set_queue_loop('d1', False)
    finish(svc)
    finish(svc)
    assert tasks(svc) == [('agency', 'done'), ('mail', 'done')]


@pytest.mark.parametrize('cut_in', [False, True])
def test_scheduled_tasks_run_once_and_never_join_the_loop(svc, cut_in):
    svc.enqueue('d1', task='mail')
    svc.enqueue('d1', task='agency')
    svc.set_queue_loop('d1', True)
    rule = ScheduleRule(id='r1', name='寄养', device_id='d1', target_key='foster', times=1, cut_in=cut_in,
                        auto_start=False)
    svc._handle_schedule_trigger(rule, 'r1@1')
    # With the loop on, even an ordinary schedule goes first instead of waiting a whole cycle.
    assert [q['task'] for q in svc.get_queue('d1')] == ['foster', 'mail', 'agency']
    assert svc.get_queue('d1')[0]['cut_in'] is cut_in
    finish(svc)
    assert tasks(svc) == [('foster', 'done'), ('mail', 'pending'), ('agency', 'pending')]


def test_without_loop_an_ordinary_schedule_still_waits_at_the_end(svc):
    svc.enqueue('d1', task='mail')
    rule = ScheduleRule(id='r1', name='邮箱', device_id='d1', target_key='agency', auto_start=False)
    svc._handle_schedule_trigger(rule, 'r1@1')
    assert [q['task'] for q in svc.get_queue('d1')] == ['mail', 'agency']


def test_a_scheduled_preset_marks_its_tasks_as_scheduled(svc):
    preset = svc.save_preset(name='早上', items=[{'task': 'mail'}, {'task': 'agency'}])
    svc.set_queue_loop('d1', True)
    rule = ScheduleRule(id='r9', name='早上', device_id='d1', target_type='preset', target_key=preset['id'],
                        cut_in=True, auto_start=False)
    svc._handle_schedule_trigger(rule, 'r9@1')
    queue = svc.get_queue('d1')
    assert {q['schedule_id'] for q in queue} == {'r9'} and all(q['cut_in'] for q in queue)
    finish(svc)
    finish(svc)
    assert tasks(svc) == [('mail', 'done'), ('agency', 'done')]


def test_loop_api_is_open_to_paired_operators(svc):
    with TestClient(create_app(svc, owns_service=False), base_url='http://127.0.0.1:8765') as client:
        reply = client.post('/api/devices/d1/queue/loop', json={'enabled': True})
        assert reply.status_code == 200 and reply.json()['queue_loop'] is True
        assert client.post('/api/devices/d1/queue/loop', json={'enabled': 1}).status_code == 400
        assert client.post('/api/devices/nope/queue/loop', json={'enabled': True}).status_code == 404


def test_reading_team_presets_is_internal_not_a_queue_task(svc):
    catalog = {row['key']: row for row in svc.list_tasks()}
    assert catalog['roster_catalog']['internal'] is True and 'internal' not in catalog['mail']
    with pytest.raises(ValueError, match='不能设为定时计划'):
        svc.upsert_schedule({'device_id': 'd1', 'target_type': 'task', 'target_key': 'roster_catalog'})
    with pytest.raises(ValueError, match='不能加入组合方案'):
        svc.save_preset('读预设', [{'task': 'roster_catalog'}])
    svc.enqueue('d1', task='roster_catalog')   # the Settings button still runs it through the worker
    svc.set_queue_loop('d1', True)
    finish(svc)
    assert tasks(svc) == [('roster_catalog', 'done')]   # never looped back
