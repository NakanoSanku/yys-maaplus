"""组合方案: saved presets whose tasks are queued one by one, round after round."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import random
from types import SimpleNamespace

from maaplus import TaskResult
import pytest

from yys.console import plans
from yys.console.config_store import save_raw_toml

from .test_console_control_races import SAFE, build_service

NOW = datetime(2026, 11, 16, 12, 0, tzinfo=timezone(timedelta(hours=8)))


def fake_tasks(log, *, fail=(), reasons=None, skipped=()):
    from yys.handlers.common import HandlerResult, Status

    def register(app, settings, overrides=None):
        def make(key):
            def tick(_tick):
                log.append(key)
                if key in fail:
                    raise RuntimeError(f'{key} broke')
                return TaskResult.DONE
            reason = (reasons or {}).get(key, '')
            handler = SimpleNamespace(completed=int(key not in skipped), last_run=SimpleNamespace(reason=reason),
                                      settings=settings, result=HandlerResult(Status.SKIPPED, reason) if key in skipped else None)
            return app.task(key, tick, retries=0), handler
        return {key: make(key) for key in ('agency', 'digui', 'mail', 'shop', 'exploration', 'personal',
                                           'guild', 'foster', 'solo')}
    return register


def loop_plan(svc, rounds):
    """A two-task plan repeated for `rounds` rounds (what 一键绘卷 used to be)."""
    svc.save_preset('循环方案', [{'task': 'exploration', 'times': 2}, {'task': 'personal', 'times': 3}],
                    preset_id='loop', rounds=rounds)
    return svc.apply_preset('d1', 'loop')


def service(tmp_path, monkeypatch, log, **kw):
    svc = build_service(tmp_path, monkeypatch, register=fake_tasks(log, **kw))
    save_raw_toml(tmp_path / 'config.toml', SAFE, confirmed=True)
    return svc


def run(svc):
    svc.start_device('d1')
    svc.pool.get('d1').join(5)


def test_plan_loops_round_after_round_in_place_and_stops_at_the_round_count(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        loop_plan(svc, 3)
        svc.enqueue('d1', task='mail')
        assert [(q['task'], q['round'], q['rounds']) for q in svc.get_queue('d1')] == [
            ('exploration', 1, 3), ('personal', 1, 3), ('mail', 0, 0)]      # only the current round is listed
        run(svc)
        # What was queued after the plan waits until every round is done.
        assert log == ['exploration', 'personal'] * 3 + ['mail']
        assert [(q['task'], q['round'], q['status']) for q in svc.get_queue('d1')] == [
            ('exploration', 1, 'done'), ('personal', 1, 'done'), ('exploration', 2, 'done'),
            ('personal', 2, 'done'), ('exploration', 3, 'done'), ('personal', 3, 'done'), ('mail', 0, 'done')]
        messages = [e['message'] for e in svc.query_logs('d1', limit=0)]
        assert '「循环方案」第 2/3 轮开始' in messages and '「循环方案」3 轮全部完成' in messages
        assert svc._plan_runs == {}
    finally:
        svc.close()


def test_business_skip_preserves_its_reason_and_continues_the_next_item_and_round(tmp_path, monkeypatch):
    log = []
    reason = '没有可完成的事务'
    svc = service(tmp_path, monkeypatch, log, skipped=('agency',), reasons={'agency': reason})
    try:
        svc.save_preset('两轮测试', [{'task': 'agency'}, {'task': 'mail'}], preset_id='skip-plan', rounds=2)
        svc.apply_preset('d1', 'skip-plan')
        run(svc)
        assert log == ['agency', 'mail'] * 2
        rows = svc.get_queue('d1')
        assert [item['status'] for item in rows] == ['skipped', 'done'] * 2
        assert [(item['error'], item['result']['reason']) for item in rows if item['task'] == 'agency'] == [('', reason)] * 2
        history = [h for h in svc.list_history(device_id='d1') if h['task'] == 'agency']
        assert [(h['outcome'], h['reason'], h['error']) for h in history] == [('skipped', reason, '')] * 2
    finally:
        svc.close()


def test_next_plan_round_drops_the_retired_gift_end_location(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        preset = svc.save_preset('免费礼包', [{'task': 'shop'}], rounds=2)
        item, = svc.apply_preset('d1', preset['id'])
        svc._plan_runs[item['group_id']]['items'][0]['options']['end_location'] = 'gift'

        run(svc)

        assert log == ['shop', 'shop']
        assert [row['options'] for row in svc.get_queue('d1')] == [{}, {}]
    finally:
        svc.close()


def test_next_plan_round_skips_a_retired_task(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        preset = svc.save_preset('日常任务', [{'task': 'mail'}], rounds=2)
        item, = svc.apply_preset('d1', preset['id'])
        svc._plan_runs[item['group_id']]['items'].append({'task': 'illustration'})

        run(svc)

        assert log == ['mail', 'mail']
        assert [(row['task'], row['round']) for row in svc.get_queue('d1')] == [('mail', 1), ('mail', 2)]
    finally:
        svc.close()


def test_a_failed_task_ends_the_loop_but_not_the_rest_of_its_round(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log, fail=('exploration',))
    try:
        loop_plan(svc, 5)
        run(svc)
        assert log == ['exploration', 'personal']
        assert any('停在第 1/5 轮' in e['message'] and '探索' in e['message'] for e in svc.query_logs('d1', limit=0))
    finally:
        svc.close()


def test_removing_a_waiting_plan_task_ends_the_loop(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        loop_plan(svc, 5)
        waiting = svc.get_queue('d1')[1]
        svc.remove_queue_item('d1', waiting['id'])
        run(svc)
        assert log == ['exploration']
    finally:
        svc.close()


def test_guild_beaten_today_is_left_out_of_later_rounds(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log, reasons={'guild': plans.GUILD_ALREADY_BEATEN})
    try:
        svc.save_preset('绘卷带寮突', [{'task': 'exploration', 'times': 1}, {'task': 'guild'}], preset_id='p1', rounds=3)
        svc.apply_preset('d1', 'p1')
        run(svc)
        assert log == ['exploration', 'guild', 'exploration', 'exploration']
    finally:
        svc.close()


def test_random_rest_is_attached_to_the_first_task_of_a_later_round():
    rng = random.Random(7)
    run_state = plans.new_run(name='一键绘卷', items=[{'task': 'exploration', 'times': 1}], rounds=50, rest=True,
                              device_id='d1', schedule_id='', rng=rng)
    first_rest = run_state['rest_at']
    assert 5 <= first_rest <= 10
    rests = {}
    for round_number in range(1, 30):
        run_state['round'] = round_number
        options = plans.round_entries(run_state, now=NOW, rng=rng)[0]['options']
        if 'rest_s' in options:
            rests[round_number] = options['rest_s']
    assert min(rests) == first_rest + 1                 # the break follows `rest_at` completed rounds
    assert all(120 <= seconds <= 500 for seconds in rests.values()) and len(rests) >= 2


def test_rest_is_skippable_and_public_entries_cannot_carry_options(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        with pytest.raises(ValueError):
            svc.enqueue('d1', task='mail', options={'rest_s': 9999})
        # The per-round break is not saved with a plan (it is drawn anew on each run).
        assert svc.save_preset('x', [{'task': 'mail', 'options': {'rest_s': 5}}])['items'][0]['options'] == {}
        with pytest.raises(ValueError):
            svc.save_preset('x', [{'task': 'mail'}], rounds=0)
        assert svc.save_preset('x', [{'task': 'mail'}], rounds=10000)['rounds'] == 10000
    finally:
        svc.close()


def test_scheduled_plan_and_cut_in_still_deduplicate_by_occurrence(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        svc.save_preset('早上', [{'task': 'agency'}, {'task': 'digui'}, {'task': 'mail'}], preset_id='morning')
        assert len(svc.apply_preset('d1', 'morning', occurrence_id='r@1')) == 3
        assert svc.apply_preset('d1', 'morning', occurrence_id='r@1') == []
        assert len(svc.get_queue('d1')) == 3 and len(svc._plan_runs) == 1
    finally:
        svc.close()


def test_a_plan_task_cut_off_by_a_restart_ends_the_loop_and_leaves_no_run(tmp_path, monkeypatch):
    from yys.console.service import ConsoleService
    svc = service(tmp_path, monkeypatch, [])
    loop_plan(svc, 3)
    svc.enqueue('d1', task='mail')
    stale = 'plan-gone'
    with svc._lock:
        plan_items = [q for q in svc._queues['d1'] if q.group_id]
        for q in plan_items:
            q.status = 'done'
        plan_items[-1].status = 'running'
        svc._plan_runs[stale] = dict(svc._plan_runs[plan_items[0].group_id])
        svc._save_queues_locked()
    svc.close()
    again = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    try:
        assert again._plan_runs == {}
        assert [(q['task'], q['status']) for q in again.get_queue('d1')] == [
            ('exploration', 'done'), ('personal', 'failed'), ('mail', 'pending')]
        assert any('停在第 1/3 轮' in e['message'] for e in again.query_logs('d1', limit=0))
    finally:
        again.close()


def test_saving_a_queue_with_a_rest_round_drops_the_break(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        saved = svc.save_preset('带休息', [{'task': 'exploration', 'times': 1, 'options': {'rest_s': 240}}])
        assert saved['items'][0]['options'] == {}
    finally:
        svc.close()


def test_editing_a_plan_preserves_its_identity_and_in_progress_rounds(tmp_path, monkeypatch):
    from yys.console import service as service_module

    svc = service(tmp_path, monkeypatch, [])
    try:
        original = [{'task': 'solo', 'times': 1, 'options': {'soul_stage': '第2层'}}]
        saved = svc.save_preset('八岐大蛇', original, rounds=2, description='实测')
        first, = svc.apply_preset('d1', saved['id'])
        monkeypatch.setattr(service_module, 'now_iso', lambda: '2026-11-19T12:34:56Z')
        changed = [{'task': 'solo', 'times': 3, 'options': {'soul_stage': '第3层', 'team_preset': False}}]
        edited = svc.save_preset('八岐大蛇三层', changed, preset_id=saved['id'], rounds=4, description='实测')
        second, = svc.apply_preset('d1', saved['id'])
        assert edited['created_at'] == saved['created_at']
        assert first['group_id'] != second['group_id']
        assert [(q['times'], q['rounds'], q['options']) for q in svc.get_queue('d1')] == [
            (1, 2, original[0]['options']), (3, 4, changed[0]['options']),
        ]
        assert svc._plan_runs[first['group_id']]['items'] == original
    finally:
        svc.close()


def test_deleting_a_plan_keeps_linked_schedules_and_active_queue_valid(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    initial = svc.list_presets()
    try:
        with pytest.raises(ValueError, match='至少一项任务'):
            svc.save_preset('空方案', [])
        preset = svc.save_preset('测试方案', [{'task': 'agency'}], rounds=2)
        item, = svc.apply_preset('d1', preset['id'])
        rule = svc.upsert_schedule({
            'device_id': 'd1', 'name': '每日例行', 'target_type': 'preset',
            'target_key': preset['id'], 'enabled': False,
        })
        with pytest.raises(ValueError, match='每日例行.*引用了这个方案'):
            svc.delete_preset(preset['id'])
        assert [row for row in svc.list_presets() if row not in initial] == [preset]
        assert svc.list_schedules()['rules'] == [rule]
        svc.delete_schedule(rule['id'])
        svc.delete_preset(preset['id'])
        assert svc.list_presets() == initial
        assert svc.get_queue('d1') == [item]
    finally:
        svc.close()


def test_renaming_a_plan_syncs_auto_named_schedules_and_keeps_custom_names(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        preset = svc.save_preset('旧方案名', [{'task': 'agency'}], rounds=1)
        auto_daily = svc.upsert_schedule({
            'device_id': 'd1', 'name': '08:00 旧方案名', 'kind': 'daily', 'time_hhmm': '08:00',
            'target_type': 'preset', 'target_key': preset['id'], 'enabled': False,
        })
        auto_interval = svc.upsert_schedule({
            'device_id': 'd1', 'name': '每90分 旧方案名', 'kind': 'interval', 'interval_minutes': 90,
            'target_type': 'preset', 'target_key': preset['id'], 'enabled': False,
        })
        custom = svc.upsert_schedule({
            'device_id': 'd1', 'name': '每日例行', 'kind': 'daily', 'time_hhmm': '08:00',
            'target_type': 'preset', 'target_key': preset['id'], 'enabled': False,
        })

        svc.save_preset('一键日常', [{'task': 'agency'}], preset_id=preset['id'], rounds=1)
        names = {r['id']: r['name'] for r in svc.list_schedules()['rules']}
        assert names[auto_daily['id']] == '08:00 一键日常'
        assert names[auto_interval['id']] == '每90分 一键日常'
        assert names[custom['id']] == '每日例行'

        # Simulate an already-stale saved auto-name loaded on restart.
        stored_rule = svc.scheduler.get_rule(auto_daily['id'])
        assert stored_rule is not None
        svc.scheduler.upsert_rule(replace(stored_rule, name='08:00 历史旧名'))
    finally:
        svc.close()

    from yys.console.service import ConsoleService

    restarted = ConsoleService(tmp_path)
    try:
        names = {r['id']: r['name'] for r in restarted.list_schedules()['rules']}
        assert names[auto_daily['id']] == '08:00 一键日常'
        assert names[custom['id']] == '每日例行'
    finally:
        restarted.close()
