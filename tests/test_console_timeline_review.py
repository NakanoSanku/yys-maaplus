"""Offline acceptance regressions for the timeline review; never starts workers."""
from datetime import datetime, timedelta, timezone
import json
import threading

import pytest
from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.history import append_queue_history
from yys.console.models import QueueItem, ScheduleRule
from yys.console.task_info import TASK_INFO
from yys.console.timeline import _expand_rule_occurrences, compute_unit_estimates, estimate_task_duration
from yys.settings import Settings
from tests.test_console_timeline import _make_service, _SHANGHAI


def test_verified_matches_live_evidence_not_readonly_skip_or_failed_battle():
    # LIVE_TEST: final battle results, 2026-11-13 personal/exploration,
    # Round 4 results, daily results, foster placement and 月之海 results.
    assert {key for key, info in TASK_INFO.items() if info.verified} == {
        'solo', 'sougenbi', 'spirit', 'awakening', 'personal', 'guild',
        'exploration', 'signin', 'flower', 'courtyard_bonus', 'foster',
        'digui', 'secret', 'hero_experience', 'daily', 'scroll', 'liudao',
    }
    for key in ('mail', 'bond', 'illustration', 'shop', 'weekly_shop', 'qiling', 'hero_skill'):
        assert '未实测' in TASK_INFO[key].notes


# Explicit semantic contracts for EVERY catalog task, independently reviewed
# against the implementation and LIVE_TEST/PORTING. These protect the misleading
# claims found in this review without snapshotting whole paragraphs.
@pytest.mark.parametrize('key,field,required,forbidden', [
    ('solo', 'notes', '不保证关闭加成', '全部通过'),
    ('sougenbi', 'stop_when', '等待超时', '门票不足或超时'),
    ('spirit', 'stop_when', '不保证关闭加成', '停止并关闭加成'),
    ('awakening', 'stop_when', '体力不足', '停止并关闭加成'),
    ('personal', 'notes', '故意退战', '不会故意'),
    ('guild', 'stop_when', '翻页 4 次', '翻完 4 屏'),
    ('exploration', 'notes', '不自动喂食', '自动清理'),
    ('signin', 'notes', '不使用一键完成', '绝不会误点'),
    ('agency', 'summary', '永久禁用', '启用一键'),
    ('mail', 'notes', '领取流程已验收', '全部实测'),
    ('share', 'summary', '尝试', '领完'),
    ('bond', 'summary', '不发送', '发送祝福文本'),
    ('flower', 'stop_when', '花合战任务奖励', 'の'),
    ('shop', 'notes', '立即领取', '先取消'),
    ('weekly_shop', 'stop_when', '全买', '全程只读'),
    ('foster', 'notes', '第一张', '最优式神'),
    ('bounty', 'summary', '碎片或秘闻', '探索'),
    ('illustration', 'notes', '留在原处', '开启下载'),
    ('courtyard_bonus', 'notes', '周末加成补给未', '全部实测'),
    ('team', 'stop_when', '不保证退出房间', '超时后退出'),
    ('digui', 'stop_when', '进攻预算', '无限'),
    ('secret', 'notes', '不保证', '总能'),
    ('qiling', 'stop_when', '默认不点击中级罗盘', '默认停止'),
    ('hero_experience', 'notes', '默认会勾选', '默认不勾选'),
    ('hero_skill', 'stop_when', '原地报错', '弹窗、战败或预算用尽时回到探索'),
    ('daily', 'summary', '地域鬼王', '安全子项'),
    ('scroll', 'notes', '故意认输', '永不认输'),
    ('liudao', 'summary', '购买柔风', '不买商店'),
    ('liudao_jue', 'summary', '六道轰雷', '不消耗'),
    ('dark_domain', 'stop_when', '实际进攻预算', '累计完成设定'),
    ('investigation', 'notes', '支持预设阵容', '不支持预设'),
    ('duel', 'summary', '胜负均计次', '仅胜利'),
    ('hyakki', 'summary', '固定区域', '追踪鬼怪'),
    ('ultra', 'notes', '默认开启', '默认关闭召唤'),
    ('dojo', 'notes', '不保证战绩', '以保战绩'),
    ('lbs', 'notes', '没有加成开关管理', '支持加成管理'),
    ('monthly', 'stop_when', '仍可能继续下一战', '定时退出设定时停止'),
    ('golden', 'notes', '默认未启用', '默认开启'),
    ('event_phase2', 'notes', '默认未启用', '默认开启'),
])
def test_audited_task_contract(key, field, required, forbidden):
    text = getattr(TASK_INFO[key], field)
    assert required in text
    assert forbidden not in text


def test_documented_resource_defaults():
    settings = Settings()
    assert settings.personal.strategy == 'auto'
    assert settings.shop.read_only and settings.weekly_shop.read_only and settings.foster.read_only
    assert settings.hero_skill.upgrade_skill and settings.dark_domain.timed_battle
    assert not settings.qiling.intermediate_compass
    assert settings.ultra.auto_summon and settings.lbs.create_room and settings.lbs.mark
    assert not settings.golden.enabled and not settings.event_phase2.enabled


def test_estimates_ignore_zero_negative_unknown_units_and_bad_dates(tmp_path):
    for index, (completed, start, finish) in enumerate([
        (0, '2026-11-15T09:00:00+08:00', '2026-11-15T09:01:00+08:00'),
        (-3, '2026-11-15T09:00:00+08:00', '2026-11-15T09:01:00+08:00'),
        (2, 'bad-date', '2026-11-15T09:01:00+08:00'),
        (2, '2026-11-15T09:00:00+08:00', '2026-11-15T08:59:00+08:00'),
    ]):
        append_queue_history(tmp_path, dict(id=str(index), task='solo', status='done',
            completed=completed, times=100, started_at=start, finished_at=finish))
    run = tmp_path / '.maaplus/runs/no-units'
    run.mkdir(parents=True)
    (run / 'run.jsonl').write_text('\n'.join(json.dumps(event) for event in [
        dict(event='task.start', task='solo', ts='2026-11-15T09:00:00+08:00'),
        dict(event='task.done', task='solo', ts='2026-11-15T09:01:00+08:00'),
    ]))
    assert compute_unit_estimates(tmp_path) == {}
    assert estimate_task_duration('solo', 2, unit_estimates={}) == (90, 'default', 90)
    for unit in (0, -1, float('inf'), float('nan')):
        assert estimate_task_duration('solo', 2, unit_estimates={'solo': (unit, 'history')}) == (None, 'unknown', 0)


def test_history_today_terminal_filtered_before_limit_and_daily_progress(tmp_path):
    now = datetime(2026, 11, 15, 0, 30, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        svc.add_device(dict(id='one', name='一', serial='fake-one'))
        # More than 100 records from another device must not hide this device.
        append_queue_history(tmp_path, dict(id='daily', device_id='one', task='daily',
            status='done', completed=9, started_at='2026-11-15T00:00:00+08:00',
            finished_at='2026-11-15T00:05:00+08:00'))
        for i in range(101):
            append_queue_history(tmp_path, dict(id=f'other-{i}', device_id='other', task='solo',
                status='done', completed=1, finished_at='2026-11-15T00:20:00+08:00'))
        for id_, status, date in [('yesterday', 'done', '2026-11-14T23:59:00+08:00'),
                                  ('unfinished', 'recorded', '2026-11-15T00:10:00+08:00'),
                                  ('invalid', 'done', 'broken')]:
            append_queue_history(tmp_path, dict(id=id_, device_id='one', task='solo', status=status, finished_at=date))
        entries = svc.get_timeline(device_id='one')['entries']
        assert [entry['id'] for entry in entries] == ['hist-daily']
        assert (entries[0]['completed'], entries[0]['times']) == (1, 1)
    finally:
        svc.close()


def test_paused_daily_queue_missing_preset_and_io_outside_locks(tmp_path, monkeypatch):
    now = datetime(2026, 11, 15, 10, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        svc.add_device(dict(id='one', name='一', serial='fake-one'))
        preset = svc.save_preset('will disappear', [{'task': 'mail'}])
        svc.upsert_schedule(dict(id='rule', name='预设', device_id='one', kind='once',
            run_at=(now + timedelta(seconds=10)).isoformat(), target_type='preset', target_key=preset['id']))
        svc.delete_preset(preset['id'])
        running = QueueItem(id='run', task='daily', status='running', completed=3, times=1)
        pending = QueueItem(id='next', task='solo', times=2)
        svc._queues['one'] = [running, pending]
        worker = svc.pool.get('one')
        worker._state = 'paused'
        worker._current_item = running
        import yys.console.timeline as timeline
        original = timeline.compute_unit_estimates
        def checked(*args, **kwargs):
            # Another thread can acquire all locks while disk history is read.
            acquired = []
            def probe():
                for lock in (svc._lock, svc.scheduler._lock, worker._lock):
                    ok = lock.acquire(timeout=1)
                    acquired.append(ok)
                    if ok: lock.release()
            thread = threading.Thread(target=probe)
            thread.start()
            thread.join(4)
            assert acquired == [True, True, True]
            return original(*args, **kwargs)
        monkeypatch.setattr(timeline, 'compute_unit_estimates', checked)
        run, queue, schedule = svc.get_timeline()['entries']
        assert run['status'] == 'paused' and run['completed'] == 0
        assert run['expected_end'] == queue['expected_start']
        assert '暂停' in queue['note']
        assert '顺延' in schedule['note'] and '预设不存在' in schedule['note']
        assert schedule['expected_start'] == queue['expected_end']
    finally:
        svc.close()


def test_occurrences_local_weekdays_past_once_disabled_and_interval():
    now = datetime(2026, 11, 15, 23, 59, tzinfo=timezone(timedelta(hours=7)))  # Sunday
    def occurrences(rule):
        return _expand_rule_occurrences(rule, now, now + timedelta(hours=25), tz_arg=now.tzinfo)
    daily = ScheduleRule(id='d', name='Monday', device_id='one', kind='daily', time_hhmm='00:01', weekdays=[0])
    assert occurrences(daily) == [datetime(2026, 11, 16, 0, 1, tzinfo=now.tzinfo)]
    daily.enabled = False
    assert occurrences(daily) == []
    once = ScheduleRule(id='o', name='past', device_id='one', kind='once', run_at='2026-11-15T23:58:00')
    assert occurrences(once) == []
    interval = ScheduleRule(id='i', name='interval', device_id='one', kind='interval', interval_minutes=60,
        next_run_at='2026-11-16T00:15:00+07:00')
    result = occurrences(interval)
    assert len(result) == 25
    assert all(b - a == timedelta(hours=1) for a, b in zip(result, result[1:]))


@pytest.mark.parametrize('hours', ['0', '-1', '169', '1.5', 'oops', 'true'])
def test_api_rejects_invalid_hours(tmp_path, hours):
    svc = _make_service(tmp_path)
    try:
        with TestClient(create_app(service=svc)) as client:
            assert client.get('/api/timeline', params={'hours': hours}).status_code == 422
    finally:
        svc.close()


def test_deleted_device_rule_and_foster_off_are_not_projected(tmp_path):
    now = datetime(2026, 11, 15, 10, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        svc.add_device(dict(id='one', name='一', serial='fake-one'))
        svc.upsert_schedule(dict(id='rule', name='later', device_id='one', kind='once',
            run_at=(now + timedelta(hours=1)).isoformat(), target_key='mail'))
        state = tmp_path / '.maaplus/state/foster.json'
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({'next_due': (now + timedelta(hours=1)).timestamp()}))
        assert all(e['source'] != 'foster' for e in svc.get_timeline()['entries'])
        svc.delete_device('one')
        assert svc.get_timeline()['entries'] == []
        with TestClient(create_app(service=svc)) as client:
            assert client.get('/api/timeline?device_id=one').status_code == 404
    finally:
        svc.close()


def test_explicit_clock_controls_calendar_timezone(tmp_path):
    from yys.console.timeline import build_timeline
    now = datetime(2026, 11, 15, 23, 59, tzinfo=timezone(timedelta(hours=12)))
    svc = _make_service(tmp_path)
    try:
        svc.add_device(dict(id='one', name='一', serial='fake-one'))
        svc.scheduler._rules['rule'] = ScheduleRule(id='rule', name='Monday', device_id='one',
            target_key='mail', kind='daily', time_hhmm='00:01', weekdays=[0])
        entry, = build_timeline(svc, now=now, hours=1)['entries']
        assert entry['planned_at'] == '2026-11-16T00:01:00+12:00'
    finally:
        svc.close()


def test_estimator_rejects_trace_link_outside_run(tmp_path, monkeypatch):
    from pathlib import Path
    import yys.console.timeline as timeline
    run = tmp_path / '.maaplus/runs/link'
    run.mkdir(parents=True)
    trace = run / 'run.jsonl'
    trace.write_text('{}')
    original = Path.resolve
    def resolve(path, *args, **kwargs):
        return tmp_path / 'elsewhere.jsonl' if path == trace else original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'resolve', resolve)
    def forbidden(*args):
        raise AssertionError('An escaped trace must never be read')
    monkeypatch.setattr(timeline, '_parse_run_jsonl', forbidden)
    assert timeline.compute_unit_estimates(tmp_path) == {}


def test_history_api_filters_task_before_limit_and_sorts_absolute_time(tmp_path):
    svc = _make_service(tmp_path)
    try:
        records = [dict(id=f'other-{i}', task='solo', device_id='one', status='done',
                        finished_at='2026-11-15T10:00:00Z') for i in range(105)]
        records += [
            dict(id='older', task='mail', device_id='one', status='done', finished_at='2026-11-15T00:30:00+07:00'),
            dict(id='newer', task='领取邮箱', device_id='', status='done', finished_at='2026-11-14T19:00:00Z'),
            dict(id='another-device', task='mail', device_id='two', status='done', finished_at='2026-11-15T12:00:00Z'),
        ]
        path = tmp_path / '.maaplus/console/history.json'
        path.write_text(json.dumps({'items': records}), encoding='utf-8')
        with TestClient(create_app(service=svc)) as client:
            items = client.get('/api/history?limit=2&task=mail&device_id=one').json()['items']
            assert [item['id'] for item in items] == ['newer', 'older']
    finally:
        svc.close()


def test_foster_chains_after_colliding_schedule_and_queue(tmp_path):
    now = datetime(2026, 11, 15, 10, tzinfo=_SHANGHAI)
    svc = _make_service(tmp_path, now=now)
    try:
        svc.add_device(dict(id='one', name='一', serial='fake-one'))
        running = QueueItem(id='run', task='solo', times=4, completed=1, status='running')
        svc._queues['one'] = [running, QueueItem(id='pending', task='mail', times=1)]
        worker = svc.pool.get('one')
        worker._state, worker._current_item = 'running', running
        svc.upsert_schedule(dict(id='rule', name='soon', device_id='one', kind='once',
            run_at=(now + timedelta(seconds=10)).isoformat(), target_key='mail'))
        timer = tmp_path / '.maaplus/state/foster.json'
        timer.parent.mkdir(parents=True, exist_ok=True)
        timer.write_text(json.dumps({'next_due': (now + timedelta(seconds=20)).timestamp()}))
        svc.update_foster_schedule(auto_refoster=True, device_id='one')
        entries = svc.get_timeline(hours=1)['entries']
        assert [e['source'] for e in entries] == ['running', 'queue', 'schedule', 'foster']
        assert all(a['expected_end'] == b['expected_start'] for a, b in zip(entries, entries[1:]))
        assert '顺延' in entries[-1]['note']
        svc.scheduler._foster.last_triggered_due = entries[-1]['planned_at']
        assert not any(e['source'] == 'foster' for e in svc.get_timeline()['entries'])
    finally:
        svc.close()
