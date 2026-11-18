"""Queue persistence/recovery, presets, task catalog, scheduling & DST, and foster timer tests."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path

import pytest

from yys.console.models import ScheduleRule, write_json
from yys.console.scheduler import compute_next_run
from yys.console.service import ConsoleService
from yys.persistence import FosterDeadline, device_state_root


class _USEasternTZ(tzinfo):
    """PEP-495 compliant US/Eastern 2026 timezone (works without system tzdata)."""

    _STD = timedelta(hours=-5)
    _DST = timedelta(hours=1)
    _SPRING_UTC = datetime(2026, 3, 8, 7, 0, tzinfo=timezone.utc)
    _FALL_UTC = datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc)

    def _is_dst_naive(self, dt: datetime) -> bool:
        naive = dt.replace(tzinfo=None)
        if naive < datetime(2026, 3, 8, 2, 0) or naive >= datetime(2026, 11, 1, 2, 0):
            return False
        if datetime(2026, 3, 8, 2, 0) <= naive < datetime(2026, 3, 8, 3, 0):
            return getattr(dt, 'fold', 0) == 1
        if datetime(2026, 11, 1, 1, 0) <= naive < datetime(2026, 11, 1, 2, 0):
            return getattr(dt, 'fold', 0) == 0
        return True

    def utcoffset(self, dt):
        return self._STD + self.dst(dt)

    def dst(self, dt):
        if dt is None:
            return timedelta(0)
        return self._DST if self._is_dst_naive(dt) else timedelta(0)

    def tzname(self, dt):
        return 'EDT' if self.dst(dt) else 'EST'

    def fromutc(self, dt):
        if dt.tzinfo is not self:
            raise ValueError('fromutc: dt.tzinfo is not self')
        utc_naive = dt.replace(tzinfo=None)
        utc_dt = utc_naive.replace(tzinfo=timezone.utc)
        if utc_dt < self._SPRING_UTC or utc_dt >= self._FALL_UTC:
            fold = 1 if self._FALL_UTC <= utc_dt < self._FALL_UTC + timedelta(hours=1) else 0
            return (utc_naive + self._STD).replace(tzinfo=self, fold=fold)
        return (utc_naive + self._STD + self._DST).replace(tzinfo=self, fold=0)


_SHANGHAI = timezone(timedelta(hours=8))


def _make_service(tmp_path: Path, *, clock=None) -> ConsoleService:
    return ConsoleService(
        workspace_dir=tmp_path,
        clock=clock,
        start_scheduler=False,
        discovery_runner=lambda *a, **kw: None,
    )


def test_task_catalog_and_queue_lifecycle(tmp_path):
    svc = _make_service(tmp_path)
    try:
        tasks = {item['key']: item for item in svc.list_tasks()}
        assert tasks['solo']['name'] == '单人副本'
        assert tasks['solo']['takes_times'] is True
        assert tasks['foster']['takes_times'] is False
        assert tasks['daily']['takes_times'] is False
        for key in ('illustration', 'courtyard_bonus'):
            assert tasks[key]['category'] == 'routine'
            assert tasks[key]['takes_times'] is False

        dev = svc.add_device({'id': 'dev1', 'name': 'Emulator 1', 'serial': '127.0.0.1:16384'})
        q1 = svc.enqueue(dev['id'], task='solo', times=5)
        q2 = svc.enqueue(dev['id'], task='awakening', times=3)
        q3 = svc.enqueue(dev['id'], task='foster', times=1)
        assert [x['id'] for x in svc.get_queue(dev['id'])] == [q1['id'], q2['id'], q3['id']]

        reordered = svc.reorder_queue(dev['id'], [q3['id'], q1['id'], q2['id']])
        assert [x['id'] for x in reordered] == [q3['id'], q1['id'], q2['id']]

        after_remove = svc.remove_queue_item(dev['id'], q2['id'])
        assert [x['id'] for x in after_remove] == [q3['id'], q1['id']]

        preset = svc.save_preset('刷魂土+觉醒', [{'task': 'solo', 'times': 10}, {'task': 'awakening', 'times': 5}])
        added = svc.apply_preset(dev['id'], preset['id'])
        assert len(added) == 2
        assert len(svc.get_queue(dev['id'])) == 4

        cleared = svc.clear_queue(dev['id'])
        assert cleared == []
    finally:
        svc.close()


def test_restart_recovery_marks_running_and_paused_as_failed_interrupted(tmp_path):
    queues_path = tmp_path / '.maaplus/console/queues.json'
    write_json(tmp_path / '.maaplus/console/devices.json', {
        'devices': [{'id': 'dev1', 'name': 'Dev 1', 'serial': '127.0.0.1:16384'}],
    })
    write_json(queues_path, {
        'queues': {
            'dev1': [
                {'id': 'q-run', 'task': 'solo', 'times': 5, 'status': 'running', 'completed': 2},
                {'id': 'q-pause', 'task': 'spirit', 'times': 4, 'status': 'paused', 'completed': 1},
                {'id': 'q-pend', 'task': 'foster', 'times': 1, 'status': 'pending'},
            ],
        },
        'presets': [],
    })

    svc = _make_service(tmp_path)
    try:
        items = {item['id']: item for item in svc.get_queue('dev1')}
        assert items['q-run']['status'] == 'failed'
        assert items['q-run']['error'] == 'interrupted'
        assert items['q-pause']['status'] == 'failed'
        assert items['q-pause']['error'] == 'interrupted'
        # Pending item remains untouched and never auto-starts
        assert items['q-pend']['status'] == 'pending'
        assert svc.pool.get('dev1').status_snapshot()['state'] == 'idle'
    finally:
        svc.close()


def test_schedule_toggle_keeps_latest_fields_and_rolls_back_a_failed_save(tmp_path, monkeypatch):
    svc = _make_service(tmp_path, clock=lambda: datetime(2026, 11, 19, 8, tzinfo=_SHANGHAI))
    try:
        svc.add_device({'id': 'd1', 'name': '主机', 'serial': 'fixture-d1'})
        svc.upsert_schedule({'id': 'morning', 'name': '原邮件计划', 'device_id': 'd1', 'target_key': 'mail'})
        latest = svc.upsert_schedule({'id': 'morning', 'name': '更新后邮件计划', 'device_id': 'd1',
                                      'target_key': 'mail', 'time_hhmm': '09:30', 'weekdays': [3, 4]})
        with monkeypatch.context() as patch:
            def fail(*args, **kwargs):
                raise OSError('disk unavailable')

            patch.setattr('yys.console.scheduler.write_json', fail)
            with pytest.raises(OSError, match='disk unavailable'):
                svc.set_schedule_enabled('morning', False)
            assert svc.list_schedules()['rules'] == [latest]

        paused = svc.set_schedule_enabled('morning', False)
        assert paused == {**latest, 'enabled': False, 'next_run_at': ''}
        assert svc.set_schedule_enabled('morning', False) == paused
        assert svc.set_schedule_enabled('morning', True) == latest
        assert svc.list_schedules()['rules'] == [latest]
    finally:
        svc.close()


def test_schedule_computation_across_weekdays_and_dst_boundaries():
    ny = _USEasternTZ()

    # Weekdays filter: Friday after 09:00 with Mon-Fri skips Sat/Sun -> Monday
    rule_wk = ScheduleRule(id='r1', name='wk', device_id='d1', kind='daily', time_hhmm='08:30', weekdays=[0, 1, 2, 3, 4])
    friday_after = datetime(2026, 3, 6, 10, 0, tzinfo=ny)
    nxt_wk = compute_next_run(rule_wk, friday_after, tz=ny)
    assert nxt_wk is not None
    assert nxt_wk.date().isoformat() == '2026-03-09'
    assert nxt_wk.hour == 8 and nxt_wk.minute == 30

    # DST Spring Forward in NY: 2026-03-08 02:00 jumps to 03:00 (02:30 nonexistent)
    rule_sf = ScheduleRule(id='r2', name='sf', device_id='d1', kind='daily', time_hhmm='02:30')
    before_sf = datetime(2026, 3, 8, 1, 0, tzinfo=ny)
    nxt_sf = compute_next_run(rule_sf, before_sf, tz=ny)
    assert nxt_sf is not None
    assert nxt_sf.date().isoformat() == '2026-03-08'
    assert nxt_sf.astimezone(timezone.utc) > before_sf.astimezone(timezone.utc)

    # DST Fall Back in NY: 2026-11-01 01:30 occurs twice (EDT fold=0 and EST fold=1)
    rule_fb = ScheduleRule(id='r3', name='fb', device_id='d1', kind='daily', time_hhmm='01:30')
    before_fb = datetime(2026, 11, 1, 0, 30, tzinfo=ny, fold=0)
    first_fb = compute_next_run(rule_fb, before_fb, tz=ny)
    assert first_fb is not None
    assert first_fb.date().isoformat() == '2026-11-01'
    assert first_fb.fold == 0

    after_first_fb = datetime(2026, 11, 1, 1, 31, tzinfo=ny, fold=0)
    second_fb = compute_next_run(rule_fb, after_first_fb, tz=ny)
    assert second_fb is not None
    # Must advance to Nov 2 rather than firing a second time at 01:30 EST
    assert second_fb.date().isoformat() == '2026-11-02'

    # Interval across spring-forward stays strictly 60 real minutes in UTC
    rule_iv = ScheduleRule(id='r4', name='iv', device_id='d1', kind='interval', interval_minutes=60)
    at_130 = datetime(2026, 3, 8, 1, 30, tzinfo=ny)
    nxt_iv = compute_next_run(rule_iv, at_130, tz=ny)
    assert nxt_iv is not None
    assert int((nxt_iv.astimezone(timezone.utc) - at_130.astimezone(timezone.utc)).total_seconds()) == 3600


def test_missed_schedules_reported_not_executed_and_foster_due_triggers_once(tmp_path):
    tz = _SHANGHAI
    now_box = {'dt': datetime(2026, 5, 10, 12, 0, tzinfo=tz)}

    write_json(tmp_path / '.maaplus/console/devices.json', {
        'devices': [{'id': 'dev1', 'name': 'Dev 1', 'serial': '127.0.0.1:16384'}],
    })
    write_json(tmp_path / '.maaplus/console/schedules.json', {
        'rules': [
            {
                'id': 'missed-once',
                'name': 'Missed Once',
                'device_id': 'dev1',
                'kind': 'once',
                'run_at': '2026-05-10T09:00:00+08:00',
                'target_type': 'task',
                'target_key': 'solo',
                'times': 3,
                'auto_start': False,
                'enabled': True,
                'next_run_at': '2026-05-10T09:00:00+08:00',
            },
        ],
        'foster': {'auto_refoster': True, 'device_id': 'dev1', 'auto_start': False},
    })
    past_due = datetime(2026, 5, 10, 10, 0, tzinfo=tz).timestamp()
    deadline = FosterDeadline(device_state_root(tmp_path, '127.0.0.1:16384'))
    deadline.save(past_due, 'placed')

    svc = _make_service(tmp_path, clock=lambda: now_box['dt'])
    try:
        state = svc.list_schedules()
        # Both missed schedule and missed foster reported, NEITHER enqueued retroactively!
        assert len(state['missed']) == 2
        assert svc.get_queue('dev1') == []

        # Schedule a future foster due and interval rule, advance clock, verify tick triggers once
        future_due = datetime(2026, 5, 10, 14, 0, tzinfo=tz).timestamp()
        deadline.save(future_due, 'placed')
        svc.upsert_schedule({
            'id': 'iv-rule',
            'name': 'Interval',
            'device_id': 'dev1',
            'kind': 'interval',
            'interval_minutes': 30,
            'target_type': 'task',
            'target_key': 'awakening',
            'times': 2,
            'auto_start': False,
            'enabled': True,
        })

        now_box['dt'] = datetime(2026, 5, 10, 14, 5, tzinfo=tz)
        fired = svc.scheduler.tick()
        assert 'iv-rule' in fired
        assert 'foster' in fired
        q = svc.get_queue('dev1')
        # 寄养 is time-critical: it goes ahead of what is still waiting.
        assert [item['task'] for item in q] == ['foster', 'awakening']

        # Second tick at same foster deadline must not duplicate foster enqueue
        fired2 = svc.scheduler.tick()
        assert 'foster' not in fired2
    finally:
        svc.close()
