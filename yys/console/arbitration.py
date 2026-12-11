"""Game activity deadlines and stable per-device dispatch ordering."""
from datetime import datetime, timedelta
import re

from ..decisions import GUILD_TZ


TIERS = {
    1: {'demon_encounter', 'kirin', 'yinjie', 'guild_boss', 'guild_feast', 'dark_domain', 'dojo', 'duel', 'bet'},
    2: {'foster', 'barrier_card', 'delegation', 'guild'},
    4: {'solo', 'team', 'exploration', 'awakening', 'spirit', 'sougenbi', 'event_tower', 'digui', 'secret',
        'qiling', 'hero_experience', 'hero_skill', 'liudao', 'liudao_jue', 'investigation', 'monthly',
        'ultra', 'true_orochi', 'yokai_seal', 'six_paths_realms', 'otherworld_demon'},
}


def tier(task):
    return next((priority for priority, keys in TIERS.items() if task in keys), 3)


def validate(priority=None, window_end_hhmm='', deadline_minutes=None, drain_minutes=3):
    if priority is not None and (type(priority) is not int or not 1 <= priority <= 4):
        raise ValueError('优先级须为 P1 到 P4 对应的整数')
    if deadline_minutes is not None and (type(deadline_minutes) is not int or not 1 <= deadline_minutes <= 1440):
        raise ValueError('相对截止须为 1 到 1440 分钟')
    if window_end_hhmm != '' and (not isinstance(window_end_hhmm, str)
                                  or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', window_end_hhmm)):
        raise ValueError('窗口截止格式须为 HH:MM')
    if type(drain_minutes) is not int or not 0 <= drain_minutes <= 60:
        raise ValueError('窗前缓冲须为 0 到 60 分钟')


def deadline(due, window_end_hhmm, deadline_minutes, zone='local'):
    bounds = []
    if deadline_minutes is not None:
        bounds.append(due.timestamp() + deadline_minutes * 60)
    if window_end_hhmm:
        start = due.astimezone(GUILD_TZ) if zone == 'Asia/Shanghai' else due
        hour, minute = map(int, window_end_hhmm.split(':'))
        end = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if end <= start:
            end += timedelta(days=1)
        bounds.append(end.timestamp())
    return datetime.fromtimestamp(min(bounds), tz=due.tzinfo).isoformat(timespec='seconds') if bounds else ''


def rank(item, index, recent):
    end = datetime.fromisoformat(item.deadline_at).timestamp() if item.deadline_at else float('inf')
    return item.priority or tier(item.task), end, recent.get(item.account_id, 0), index


def conflicts(rules):
    devices = {}
    for rule in rules:
        if rule['enabled'] and rule['next_run_at'] and rule['auto_start']:
            due = datetime.fromisoformat(rule['next_run_at'])
            end = deadline(due, rule['window_end_hhmm'], rule['deadline_minutes'], rule['timezone'])
            devices.setdefault(rule['device_id'], []).append((due.timestamp(), end, rule))
    result = []
    for device_id, rows in devices.items():
        rows.sort(key=lambda row: (row[0], row[2]['priority'], row[1] or 'z', row[2]['id']))
        for index, (start, end, rule) in enumerate(rows):
            until = datetime.fromisoformat(end).timestamp() if end else start
            for next_start, next_end, other in rows[index + 1:]:
                if next_start > until:
                    break
                order = sorted(((rule, end), (other, next_end)),
                    key=lambda row: (row[0]['priority'], datetime.fromisoformat(row[1]).timestamp() if row[1] else float('inf'),
                                     row[0]['next_run_at'], row[0]['id']))
                first, second = [row[0] for row in order]
                result.append({'device_id': device_id, 'first_rule_id': first['id'], 'second_rule_id': second['id'],
                               'at': other['next_run_at'], 'suggestion': f"优先执行「{first['name']}」，「{second['name']}」在窗口内顺延"})
    return result
