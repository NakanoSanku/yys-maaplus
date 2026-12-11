"""Queue admission, inventory preflight and settlement across a capacity pause."""

from datetime import datetime, timezone
from types import SimpleNamespace

from maaplus import CONTINUE, DONE, YIELD
import pytest

from yys import bootstrap
from yys.console.config_store import save_raw_toml
from yys.console.models import QueueItem, read_json
from yys.console.workers.soul_capacity import QueueCapacityWatch
from yys.handlers.common import HandlerResult, Status
from yys.persistence import device_state_root
from yys.settings import parse_toml
from yys.soul_capacity import Capacity, CapacityLedger
from yys.steps import requested_round_boundary
from yys.tasks import find_task
from .test_console_control_races import SAFE, build_service
from .test_console_plans import run


PREEMPTIVE = (SAFE + 'auto_preemptive_soul_cleanup=true\n[solo]\nbuffs=[]\n[soul_cleanup]\n'
              'mode="offer"\ndry_run=false\nbatch_mode="native"\nnative_filters=["1星","0-2"]\n')


@pytest.mark.parametrize('cleanup_failure', ['', 'receipt', 'exception'])
def test_capacity_boundary_resumes_thirty_rounds_with_one_completion(tmp_path, monkeypatch, cleanup_failure):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    boundaries, preflights, segments, events = [], [], [], []

    def register(app, settings, overrides=None):
        times = (overrides or {}).get('solo', {}).get('times', settings.solo.times)
        battle = SimpleNamespace(completed=0, victories=0, defeats=0, stamina_battles=0, progress_target=times)
        solo = SimpleNamespace(last_run=battle, result=None, budget_battle_limit=None)
        cleanup = SimpleNamespace(result=None)

        def fight(_tick):
            if battle.completed == 0:
                segments.append((times, solo.budget_battle_limit))
            battle.completed += 1
            battle.victories += 1
            battle.stamina_battles += 1
            if battle.completed == times:
                return DONE
            return YIELD if requested_round_boundary.get()('solo') else CONTINUE

        def check_capacity(_tick):
            preflights.append(cleanup.preemptive)
            if len(preflights) == 1 and cleanup_failure:
                if cleanup_failure == 'exception':
                    raise RuntimeError('御魂整理回执异常')
                cleanup.result = HandlerResult(Status.SKIPPED, '未确认库容整理', {'capacity_checked': False})
                return DONE
            CapacityLedger().observe(Capacity(6336, 7000))
            cleanup.result = HandlerResult(Status.SKIPPED, '核对后库容充足', {'capacity_checked': True, 'cleared': False})
            return DONE

        return {
            'solo': (app.task(find_task('solo').name, fight, retries=0), solo),
            'soul_cleanup': (app.task(find_task('soul_cleanup').name, check_capacity, retries=0), cleanup),
        }

    svc = build_service(tmp_path, monkeypatch, config=PREEMPTIVE, register=register)
    try:
        assert save_raw_toml(tmp_path / 'config.toml', PREEMPTIVE, confirmed=True)['saved']
        CapacityLedger(device_state_root(tmp_path, 'fake')).observe(Capacity(6184, 7000))
        preset = svc.save_preset('预防性清魂', [{'task': 'solo', 'times': 50, 'stamina_cost': 4}], max_stamina_budget=200)
        original, = svc.apply_preset('d1', preset['id'])
        worker = svc.pool.get('d1')
        publish = svc.broadcaster.publish

        def observe_event(event):
            if event['type'] == 'task_finished':
                events.append(event['item']['status'])
            publish(event)

        finished = worker._on_item_finished

        def observe_boundary(device_id, item):
            finished(device_id, item)
            if item.status == 'pending':
                saved = read_json(svc._queues_path, {})
                boundaries.append((item, saved['queues'][device_id][0], not svc.list_history(device_id=device_id),
                                   svc._plan_runs[item.group_id]['budget_reserved']))

        monkeypatch.setattr(svc.broadcaster, 'publish', observe_event)
        monkeypatch.setattr(worker, '_on_item_finished', observe_boundary)
        run(svc)

        item, persisted, empty_history, budget = boundaries[0]
        resumed = QueueItem.from_dict(persisted)
        assert resumed.resume_checkpoint == item.resume_checkpoint
        assert resumed.resume_checkpoint['soul_capacity_boundary'] == 1
        assert resumed.resume_checkpoint['completed'] == resumed.resume_checkpoint['battles'] == 20
        assert resumed.completed == 20 and resumed.progress_target == 50
        assert resumed.finished_at == '' and resumed.result is None and resumed.status == 'pending'
        assert empty_history and budget == 200

        if cleanup_failure:
            _, held, empty_history, budget = boundaries[1]
            assert held['resume_checkpoint'] == resumed.resume_checkpoint and held['completed'] == 20
            assert held['budget_battle_limit'] == 50 and budget == 200 and empty_history
            assert events == [] and held['result']['details']['manual_input_required'] is True
            hold = svc.list_devices()[0]['manual_hold']
            assert svc.dismiss_manual_hold('d1', hold['run_id']) == {'ok': True}
            run(svc)

        assert len(boundaries) == (2 if cleanup_failure else 1)
        assert preflights == [(.92, 12, 'solo')] * (2 if cleanup_failure else 1)
        assert segments == [(50, 50), (30, 30)]
        final, = svc.get_queue('d1')
        assert (final['id'], final['status'], final['completed']) == (original['id'], 'done', 50)
        details = final['result']['details']
        assert details['wins'] == details['stamina_battles'] == 50 and details['defeats'] == 0
        history, = svc.list_history(device_id='d1')
        assert history['outcome'] == 'done' and history['completed'] == 50
        assert events == ['done']
    finally:
        svc.close()


def test_capacity_watch_limits_forecast_to_remaining_fights(tmp_path):
    when = datetime(2026, 12, 10, tzinfo=timezone.utc)
    settings = parse_toml(PREEMPTIVE, source='config.toml')
    watch = QueueCapacityWatch.build('solo', settings.solo, settings.guards, root=tmp_path,
        completed=48, safe_mode=False, grouped=False, clock=lambda: when, times=2)
    watch.ledger.observe(Capacity(6400, 7000), when)
    assert watch.forecast()['projected'] == 6416
    assert not watch.request_boundary('solo')
    watch.credit(49)
    assert watch.rounds == 1 and not watch.pause_at_boundary()
    watch.ledger.observe(Capacity(6500, 7000), when)
    assert not watch.request_boundary('solo')
    watch.credit(50)
    assert watch.rounds == 0 and not watch.pause_at_boundary()


@pytest.mark.parametrize('config', [PREEMPTIVE.replace('mode="offer"', 'mode="feed"'),
    PREEMPTIVE.replace('native_filters=["1星","0-2"]', 'native_scheme="已保存方案"')])
def test_preemptive_cleanup_requires_offering_with_inventory_receipts(config):
    with pytest.raises(ValueError, match='原生奉纳'):
        parse_toml(config, source='config.toml')
    parse_toml(config.replace('auto_preemptive_soul_cleanup=true', 'auto_preemptive_soul_cleanup=false'),
               source='config.toml')


def test_capacity_boundary_restores_a_legacy_boolean_checkpoint():
    item = QueueItem.from_dict({'id': 'item', 'task': 'solo', 'resume_checkpoint': {
        'completed': 20, 'soul_capacity_boundary': True, 'unrelated_boolean': True,
    }})
    assert item.resume_checkpoint == {'completed': 20, 'soul_capacity_boundary': 1}
