from datetime import datetime, timedelta, timezone

import pytest

from yys.console.guild_calendar import guild_week
from yys.console.logs import EventBroadcaster
from yys.console.models import QueueItem, ScheduleRule
from yys.console.scheduler import ScheduleManager, compute_next_run
from yys.console.service import ConsoleService


def test_configured_active_hours_delay_without_randomizing_the_trigger():
    zone = timezone(timedelta(hours=8))
    rule = ScheduleRule('daily', '每日', 'demo', time_hhmm='03:00', active_start='07:30', active_end='23:30')
    time = datetime(2026, 12, 14, 6, 0, tzinfo=zone)
    ScheduleManager.validate_rule(rule)
    assert compute_next_run(rule, time) == time.replace(hour=7, minute=30)
    assert compute_next_run(rule, time.replace(hour=23)) == (time + timedelta(days=1)).replace(hour=7, minute=30)
    rule.active_start, rule.active_end, rule.time_hhmm = '22:00', '07:00', '14:00'
    assert compute_next_run(rule, time) == time.replace(hour=22)


def test_once_survives_a_closed_window_and_runs_once_when_it_opens(tmp_path):
    now = datetime(2026, 12, 14, 6, 0, tzinfo=timezone(timedelta(hours=8)))
    fired = []
    options = dict(broadcaster=EventBroadcaster(), on_trigger=lambda rule, _: fired.append(rule.id),
                   clock=lambda: now)
    manager = ScheduleManager(tmp_path, **options)
    rule = ScheduleRule('once', '单次', 'demo', kind='once', run_at=now.replace(hour=4).isoformat(),
                        active_start='07:30', active_end='23:30', retry_limit=1)
    assert manager.upsert_rule(rule).next_run_at == now.replace(hour=7, minute=30).isoformat()

    now = now.replace(hour=23, minute=45)
    assert manager.tick() == []
    assert manager.get_rule(rule.id).next_run_at == (now + timedelta(days=1)).replace(hour=7, minute=30).isoformat()
    manager = ScheduleManager(tmp_path, **options)
    now = (now + timedelta(days=1)).replace(hour=7, minute=30)
    assert manager.tick() == [rule.id]
    assert ScheduleManager(tmp_path, **options).get_rule(rule.id).next_run_at == ''
    assert fired == [rule.id]


def test_countdown_update_respects_the_current_schedule_window(tmp_path):
    now = datetime(2026, 12, 14, 6, 0, tzinfo=timezone.utc)
    manager = ScheduleManager(tmp_path, broadcaster=EventBroadcaster(), on_trigger=lambda *_: None, clock=lambda: now)
    rule = ScheduleRule('renew', '续排', 'demo', target_key='delegation', account_id='small',
                        timezone='Asia/Shanghai', time_hhmm='18:00', active_start='16:00', active_end='22:00')
    manager.upsert_rule(rule)
    item = QueueItem('last', 'delegation', schedule_id=rule.id, account_id='small')
    assert manager.reschedule_from_countdown('demo', item, (now + timedelta(minutes=30)).timestamp())
    assert manager.get_rule(rule.id).next_run_at == '2026-12-14T16:00:00+08:00'


def test_a_week_of_configured_guild_events_uses_beijing_time_on_any_host():
    options = dict(boss_at='16:00', feast_at='21:00', feast_weekdays=[2], raid_at='08:30', daily_at='10:00')
    rules = guild_week('demo', 'player', **options)
    assert len(rules) == 6
    after = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
    zone = timezone(timedelta(hours=8))
    seen = set()
    evening = {}
    for rule in rules:
        ScheduleManager.validate_rule(rule)
        due = compute_next_run(rule, after, tz=timezone.utc)
        while due < after + timedelta(days=7):
            wall = due.astimezone(zone)
            assert due == wall and due.utcoffset() == timedelta(hours=8)
            assert due not in seen
            seen.add(due)
            if wall.hour == 19:
                evening[wall.weekday()] = rule.target_key
            due = compute_next_run(rule, due, tz=timezone.utc)
    assert evening == {day: 'kirin' if day < 4 else 'yinjie' for day in range(7)}
    kirin = next(rule for rule in rules if rule.target_key == 'kirin')
    assert kirin.window_end_hhmm == '23:00'
    with pytest.raises(ValueError, match='时段重叠'):
        guild_week('demo', 'player', **{**options, 'feast_at': '19:30'})

    for start in ('06:00', '12:00', '21:30'):
        modified = guild_week('demo', 'player', kirin_at=start, **{**options, 'feast_weekdays': [4]})
        daytime = next(rule for rule in modified if rule.target_key == 'kirin')
        assert (daytime.id, daytime.time_hhmm, daytime.window_end_hhmm) == (kirin.id, start, '23:00')
    for start in ('05:59', '23:00'):
        with pytest.raises(ValueError, match='开放时段'):
            guild_week('demo', 'player', kirin_at=start, **options)


def test_guild_calendar_installs_the_same_kirin_deadline_it_previews(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    try:
        service.add_device({'id': 'demo', 'serial': 'fake'})
        payload = dict(device_id='demo', kirin_at='10:30', boss_at='16:00', feast_at='21:00', feast_weekdays=[2],
                       raid_at='08:00', daily_at='09:15', block_minutes=60)
        preview = service.configure_guild_week(payload)
        kirin = next(rule for rule in preview['rules'] if rule['target_key'] == 'kirin')
        assert (kirin['time_hhmm'], kirin['window_end_hhmm'], kirin['priority']) == ('10:30', '23:00', 1)
        assert service.scheduler.get_rule(kirin['id']) is None
        assert service.configure_guild_week({**payload, 'apply': True})['applied']
        installed = service.scheduler.get_rule(kirin['id'])
        assert (installed.time_hhmm, installed.window_end_hhmm) == ('10:30', '23:00')
    finally:
        service.close()
