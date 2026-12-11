from types import SimpleNamespace

import pytest
from maaplus import DONE
from yys.console.config_store import save_raw_toml
from yys.console.models import QueuePreset
from yys.guards import ResourceExhausted
from yys.tasks import find_task
from yys.handlers.common import HandlerResult, Status
from .test_console_control_races import SAFE, build_service
from .test_console_plans import run


def resource_service(tmp_path, monkeypatch, *, exhausted=(), refilled=True):
    calls = []
    def register(app, settings, overrides=None):
        def make(key):
            handler = SimpleNamespace(completed=0, last_run=None, settings=getattr(settings, key),
                                      result=None)
            def execute(tick):
                calls.append(key)
                if key in exhausted and (not refilled or calls.count(key) == 1):
                    raise ResourceExhausted('stamina', settings.guards.on_no_stamina)
                details = {'refilled': refilled} if key == 'stamina_box' else {}
                handler.completed = (overrides or {}).get(key, {}).get('times') or 1
                handler.last_run = SimpleNamespace(completed=handler.completed)
                handler.result = HandlerResult(Status.COMPLETED, '', details)
                return DONE
            return app.task(find_task(key).name, execute, retries=0), handler
        return {key: make(key) for key in ('solo', 'exploration', 'mail', 'foster', 'personal', 'stamina_box')}
    svc = build_service(tmp_path, monkeypatch, register=register)
    save_raw_toml(tmp_path / 'config.toml', SAFE, confirmed=True)
    return svc, calls


@pytest.mark.parametrize('policy,refilled,expected', [
    ('skip_stamina_tasks', False, ['solo', 'mail', 'foster', 'personal']),
    ('refill_from_stamina_box', True, ['solo', 'stamina_box', 'solo', 'exploration', 'mail', 'foster', 'personal']),
    ('refill_from_stamina_box', False, ['solo', 'stamina_box', 'mail', 'foster', 'personal']),
    ('stop', False, ['solo']),
])
def test_no_stamina_policy_through_queue_worker(tmp_path, monkeypatch, policy, refilled, expected):
    svc, calls = resource_service(tmp_path, monkeypatch, exhausted={'solo'}, refilled=refilled)
    try:
        tasks = ['solo', 'exploration', 'mail', 'foster', 'personal']
        preset = svc.save_preset('资源管理', [{'task': key} for key in tasks], on_no_stamina=policy)
        svc.apply_preset('d1', preset['id'])
        run(svc)
        assert calls == expected
        if policy == 'skip_stamina_tasks':
            skipped = svc.get_queue('d1')[1]
            assert skipped['status'] == 'skipped' and skipped['result']['details']['policy_skip']
    finally:
        svc.close()


def test_plan_budget_and_conditions_are_applied_before_worker_input(tmp_path, monkeypatch):
    svc, calls = resource_service(tmp_path, monkeypatch)
    try:
        preset = svc.save_preset('按预算', [{'task': 'solo', 'times': 90, 'stamina_cost': 6},
            {'task': 'exploration', 'times': 1, 'stamina_cost': 3},
            {'task': 'personal', 'only_if': 'tickets_full'}, {'task': 'mail'}], max_stamina_budget=13)
        svc.apply_preset('d1', preset['id'])
        run(svc)
        assert calls == ['solo', 'mail']
        rows = svc.get_queue('d1')
        assert rows[0]['times'] == 2 and rows[1]['status'] == rows[2]['status'] == 'skipped'
        assert QueuePreset.from_dict(preset).max_stamina_budget == 13
    finally:
        svc.close()


@pytest.mark.parametrize('policy,expected', [('stop', ['solo']), ('continue', ['solo', 'mail'])])
def test_plan_failure_policy_controls_subsequent_tasks(tmp_path, monkeypatch, policy, expected):
    from .test_console_plans import service
    calls = []
    svc = service(tmp_path, monkeypatch, calls, fail={'solo'})
    try:
        preset = svc.save_preset('失败处理', [{'task': 'solo'}, {'task': 'mail', 'only_if': 'previous_failed'}],
                                 on_task_failed=policy)
        svc.apply_preset('d1', preset['id'])
        run(svc)
        assert calls == expected
    finally:
        svc.close()

def test_chapters_keep_their_own_target_and_release_confirmed_unused_budget():
    from yys.console import plans
    from yys.console.models import QueueItem
    plan = {'items': [{'task': 'exploration'}, {'task': 'awakening'}], 'max_stamina_budget': 12}
    item = QueueItem(id='first', task='exploration', times=9, plan_index=0)
    assert plans.admission(plan, item) == ('', 9, 4)
    assert plan['budget_reserved'] == 12
    item.budget_battle_limit = 4
    plans.settle_budget(plan, item, {'stamina_battles': 2})
    assert plan['budget_reserved'] == 6
    item = QueueItem(id='next', task='awakening', times=3, plan_index=1)
    assert plans.admission(plan, item) == ('', 1, 1)


def test_tower_without_verified_stamina_price_can_run_only_ticket_battles():
    from yys.console import plans
    from yys.console.models import QueueItem
    plan = {'items': [{'task': 'event_tower'}], 'max_stamina_budget': 60}
    item = QueueItem(id='tower', task='event_tower', times=50, plan_index=0)
    assert plans.admission(plan, item) == ('', 50, 0)
    assert plan['budget_reserved'] == 0

def test_device_loop_preserves_single_round_plan_budget(tmp_path, monkeypatch):
    svc, calls = resource_service(tmp_path, monkeypatch)
    try:
        svc.set_queue_loop('d1', True)
        preset = svc.save_preset('单轮额度', [{'task': 'solo', 'times': 2, 'stamina_cost': 6},
                                          {'task': 'mail'}], max_stamina_budget=12)
        svc.apply_preset('d1', preset['id'])
        run(svc)
        assert calls == ['solo', 'mail']
        assert all(row['status'] == 'done' for row in svc.get_queue('d1'))
    finally:
        svc.close()


def test_remote_plan_cannot_enable_box_refill_without_local_configuration(tmp_path, monkeypatch):
    from yys.console.safety import OperatorOptionsDenied
    svc, _ = resource_service(tmp_path, monkeypatch)
    try:
        preset = svc.save_preset('只许本地启用', [{'task': 'solo'}], on_no_stamina='refill_from_stamina_box')
        with pytest.raises(OperatorOptionsDenied, match='本机管理员'):
            svc.apply_preset('d1', preset['id'], operator=True)
        assert not svc.get_queue('d1')
    finally:
        svc.close()
