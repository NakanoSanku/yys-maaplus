"""组合方案: 一键日常 / 一键绘卷 are plans whose tasks are queued one by one, round after round."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import random
from types import SimpleNamespace

from maaplus import TaskResult
import pytest

from yys.console import plans
from yys.console.config_store import save_raw_toml
from yys.settings import Settings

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
        return {key: make(key) for key in ('signin', 'agency', 'digui', 'mail', 'exploration', 'personal',
                                           'guild', 'foster', 'solo')}
    return register


def service(tmp_path, monkeypatch, log, **kw):
    svc = build_service(tmp_path, monkeypatch, register=fake_tasks(log, **kw))
    save_raw_toml(tmp_path / 'config.toml', SAFE, confirmed=True)
    return svc


def run(svc):
    svc.start_device('d1')
    svc.pool.get('d1').join(5)


def test_seeded_plans_spell_out_what_the_composite_tasks_did(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    try:
        by_id = {preset['id']: preset for preset in svc.list_presets()}
        defaults = Settings()
        daily = by_id[plans.DAILY_PLAN_ID]
        assert daily['name'] == '一键日常' and daily['rounds'] == 1
        assert [i['task'] for i in daily['items']] == [k for k in defaults.daily.order if getattr(defaults.daily, k)]
        scroll = by_id[plans.SCROLL_PLAN_ID]
        assert scroll['name'] == '一键绘卷' and scroll['rounds'] == defaults.scroll.times and scroll['rest'] is True
        assert [(i['task'], i['times'], i['options']) for i in scroll['items']] == [
            ('exploration', defaults.scroll.exploration_times, {'profile': 'scroll'}),
            ('personal', defaults.scroll.personal_times, {'profile': 'scroll'})]
        assert 'preset-daily-oneclick' not in by_id          # the opaque default preset is gone
        assert {t['key']: t['plan_id'] for t in svc.list_tasks() if t['plan_id']} == {
            'daily': plans.DAILY_PLAN_ID, 'scroll': plans.SCROLL_PLAN_ID}
    finally:
        svc.close()


def test_deleted_plans_are_not_seeded_again(tmp_path, monkeypatch):
    svc = service(tmp_path, monkeypatch, [])
    svc.delete_preset(plans.SCROLL_PLAN_ID)
    svc.close()
    from yys.console.service import ConsoleService
    again = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    try:
        assert plans.SCROLL_PLAN_ID not in {p['id'] for p in again.list_presets()}
    finally:
        again.close()


def test_adding_the_daily_task_queues_its_tasks_one_by_one(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log, fail=('agency',))
    try:
        added = svc.enqueue('d1', task='daily', times=1)
        queue = svc.get_queue('d1')
        assert [q['task'] for q in queue] == ['signin', 'agency', 'digui', 'mail']
        assert {q['group_name'] for q in queue} == {'一键日常'} and len({q['group_id'] for q in queue}) == 1
        assert added['task'] == 'signin'
        run(svc)
        # One task failing no longer hides or stops the others; each has its own result and history.
        assert log == ['signin', 'agency', 'digui', 'mail']
        assert [q['status'] for q in svc.get_queue('d1')] == ['done', 'failed', 'done', 'done']
        assert len(svc.list_history(device_id='d1')) == 4
    finally:
        svc.close()


def test_plan_loops_round_after_round_in_place_and_stops_at_the_round_count(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        svc.save_preset('一键绘卷', [{'task': 'exploration', 'times': 2, 'options': {'profile': 'scroll'}},
                                     {'task': 'personal', 'times': 3, 'options': {'profile': 'scroll'}}],
                        preset_id=plans.SCROLL_PLAN_ID, rounds=3)
        svc.apply_preset('d1', plans.SCROLL_PLAN_ID)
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
        assert '「一键绘卷」第 2/3 轮开始' in messages and '「一键绘卷」3 轮全部完成' in messages
        assert svc._plan_runs == {}
    finally:
        svc.close()


def test_business_skip_preserves_its_reason_and_continues_the_next_item_and_round(tmp_path, monkeypatch):
    log = []
    reason = '一键完成未开启（[agency] one_click = false）'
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


def test_adding_the_scroll_task_uses_the_given_count_as_rounds(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        svc.enqueue('d1', task='scroll', times=2)
        assert {q['rounds'] for q in svc.get_queue('d1')} == {2}
        run(svc)
        assert log == ['exploration', 'personal'] * 2
    finally:
        svc.close()


def test_a_failed_task_ends_the_loop_but_not_the_rest_of_its_round(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log, fail=('exploration',))
    try:
        svc.enqueue('d1', task='scroll', times=5)
        run(svc)
        assert log == ['exploration', 'personal']
        assert any('停在第 1/5 轮' in e['message'] and '探索' in e['message'] for e in svc.query_logs('d1', limit=0))
    finally:
        svc.close()


def test_removing_a_waiting_plan_task_ends_the_loop(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        svc.enqueue('d1', task='scroll', times=5)
        waiting = svc.get_queue('d1')[1]
        svc.remove_queue_item('d1', waiting['id'])
        run(svc)
        assert log == ['exploration']
    finally:
        svc.close()


def test_scroll_tasks_run_with_the_scroll_rules(tmp_path, monkeypatch):
    seen = {}

    def register(app, settings, overrides=None):
        seen['stop_when_tickets_full'] = settings.exploration.stop_when_tickets_full
        seen['overrides'] = overrides
        return {'exploration': (app.task('exploration', lambda _t: TaskResult.DONE),
                                SimpleNamespace(completed=1, last_run=None))}
    svc = build_service(tmp_path, monkeypatch, register=register)
    save_raw_toml(tmp_path / 'config.toml', SAFE, confirmed=True)
    try:
        assert Settings().exploration.stop_when_tickets_full is False
        svc.save_preset('只探索', [{'task': 'exploration', 'times': 7, 'options': {'profile': 'scroll'}}],
                        preset_id='p1')
        svc.apply_preset('d1', 'p1')
        run(svc)
        assert svc.get_queue('d1')[0]['status'] == 'done'
        assert seen == {'stop_when_tickets_full': True, 'overrides': {'exploration': {'times': 7}}}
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
        assert len(svc.apply_preset('d1', plans.DAILY_PLAN_ID, occurrence_id='r@1')) == 4
        assert svc.apply_preset('d1', plans.DAILY_PLAN_ID, occurrence_id='r@1') == []
        assert len(svc.get_queue('d1')) == 4 and len(svc._plan_runs) == 1
    finally:
        svc.close()


def test_a_saved_plan_naming_scroll_keeps_its_round_count(tmp_path, monkeypatch):
    log = []
    svc = service(tmp_path, monkeypatch, log)
    try:
        svc.save_preset('旧方案', [{'task': 'mail'}, {'task': 'scroll', 'times': 3}], preset_id='old')
        svc.apply_preset('d1', 'old')
        run(svc)
        assert log == ['mail'] + ['exploration', 'personal'] * 3
    finally:
        svc.close()


def test_a_plan_task_cut_off_by_a_restart_ends_the_loop_and_leaves_no_run(tmp_path, monkeypatch):
    from yys.console.service import ConsoleService
    svc = service(tmp_path, monkeypatch, [])
    svc.enqueue('d1', task='scroll', times=3)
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
        saved = svc.save_preset('带休息', [{'task': 'exploration', 'times': 1,
                                            'options': {'profile': 'scroll', 'rest_s': 240}}])
        assert saved['items'][0]['options'] == {'profile': 'scroll'}
    finally:
        svc.close()
