"""Conflict-checked task schedules for a Beijing-time guild calendar."""
from datetime import datetime, time, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from ..decisions import KIRIN_CLOSE_HOUR, KIRIN_OPEN_HOUR, KIRIN_WEEKDAYS, KIRIN_WINDOW_LABEL
from .models import ScheduleRule
from .scheduler import _parse_hhmm


OFFICER_ACTIVITIES = {'dojo': '道馆', 'dark_domain': '狭间暗域', 'kirin': '狩猎战', 'guild_feast': '阴阳寮宴会'}


def officer_opening_slot(week_start, activity, weekday, time_hhmm):
    if (not isinstance(activity, str) or activity not in OFFICER_ACTIVITIES
            or type(weekday) is not int or not 0 <= weekday <= 6 or not isinstance(time_hhmm, str)):
        raise ValueError('请选择有效的寮活动和周历时段')
    hour, minute = _parse_hhmm(time_hhmm)
    if activity == 'kirin' and (weekday not in KIRIN_WEEKDAYS or not KIRIN_OPEN_HOUR <= hour < KIRIN_CLOSE_HOUR):
        raise ValueError(f'狩猎战时段须在开放日和北京时间 {KIRIN_WINDOW_LABEL} 内')
    start = datetime.combine(week_start + timedelta(days=weekday), time(hour, minute), timezone(timedelta(hours=8)))
    return {'activity': activity, 'name': OFFICER_ACTIVITIES[activity], 'at': start.isoformat(timespec='minutes')}


def guild_week(device_id, account_id, *, boss_at, feast_at, feast_weekdays, raid_at, daily_at,
               kirin_at='19:00', block_minutes=60):
    if (type(block_minutes) is not int or not 1 <= block_minutes <= 180
            or not isinstance(feast_weekdays, list) or not feast_weekdays
            or any(type(day) is not int or not 0 <= day <= 6 for day in feast_weekdays)):
        raise ValueError('请选择寮宴会执行日和有效的时段预留分钟数')
    week = []
    occupied = {}
    for task, name, target, days in (
        ('kirin', '鬼王麒麟', kirin_at, list(KIRIN_WEEKDAYS)),
        ('yinjie', '阴界之门', '19:00', [4, 5, 6]),
        ('guild_boss', '首领退治', boss_at, [5]),
        ('guild_feast', '寮宴会', feast_at, sorted(set(feast_weekdays))),
        ('guild', '寮突破', raid_at, list(range(7))),
        ('guild_daily', '寮祈愿及捐献', daily_at, list(range(7))),
    ):
        if not isinstance(target, str):
            raise ValueError('请按北京时间填写 HH:MM 开始时间')
        hour, minute = _parse_hhmm(target)
        if task == 'kirin' and not KIRIN_OPEN_HOUR <= hour < KIRIN_CLOSE_HOUR:
            raise ValueError(f'请将鬼王麒麟开始时间设在北京时间 {KIRIN_WINDOW_LABEL} 开放时段内')
        for day in days:
            for slot in range(day * 1440 + hour * 60 + minute, day * 1440 + hour * 60 + minute + block_minutes):
                if previous := occupied.get(slot % (7 * 1440)):
                    raise ValueError(f'「{name}」与「{previous}」的预留运行时段重叠')
                occupied[slot % (7 * 1440)] = name
        key = uuid5(NAMESPACE_URL, f'yys-guild-week/{device_id}/{account_id}/{task}').hex
        week.append(ScheduleRule(id=f'guild-week-{key}', name=name, device_id=device_id, account_id=account_id,
                                 target_key=task, timezone='Asia/Shanghai', time_hhmm=target, weekdays=days,
                                 window_end_hhmm=f'{KIRIN_CLOSE_HOUR:02d}:00' if task == 'kirin' else ''))
    return week
