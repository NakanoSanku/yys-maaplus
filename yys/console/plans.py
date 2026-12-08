"""Plans (组合方案): presets spelled out as visible queue items.

A plan is a preset with a round count. Applying it puts one round of ordinary tasks in the
queue as a group; when the round's last task ends, the next round is queued in its place.
"""
from __future__ import annotations

from datetime import datetime
import math
import random
from typing import Any

from ..decisions import GUILD_TZ, guild_day, rest_range, rest_rounds
from ..tasks import INTERNAL_TASK_KEYS, find_task, task_option_keys, validate_task_options, validate_task_times

# A plan keeps each task's supported choices and the plan's own rest marker.
PLAN_OPTIONS = {'rest_s'}
GUILD_ALREADY_BEATEN = 'guild target already defeated'
BREAKING_STATUSES = ('failed', 'cancelled')
TZ = GUILD_TZ


def validate_preset_items(items: Any) -> list[dict[str, Any]]:
    if not isinstance(items, list) or not items:
        raise ValueError('请添加至少一项任务')
    normalized = []
    for entry in items:
        if not isinstance(entry, dict):
            raise ValueError('方案任务必须是对象')
        spec = find_task(str(entry.get('task') or ''))
        if spec.key in INTERNAL_TASK_KEYS:
            raise ValueError(f'「{spec.name}」请在设置中执行，不能加入组合方案')
        times = entry.get('times')
        validate_task_times(spec.key, times)
        options = entry.get('options')
        if isinstance(options, dict):
            options = {key: value for key, value in options.items() if key != 'rest_s'}
        normalized.append({'task': spec.key, 'times': times, 'options': validate_task_options(spec.key, options)})
    return normalized


def clean_options(task: str, options: Any) -> dict[str, Any]:
    retained = task_option_keys(task) | PLAN_OPTIONS
    return {key: value for key, value in dict(options or {}).items() if key in retained}


def next_rest_gap(rng: random.Random) -> int:
    return rest_rounds(rng.randint(5, 10), rng.randint(5, 10))


def new_run(*, name: str, items: list[dict[str, Any]], rounds: int, rest: bool, device_id: str,
            schedule_id: str, rng: random.Random) -> dict[str, Any]:
    return {
        'name': name, 'device_id': device_id, 'schedule_id': schedule_id,
        'items': [{'task': i['task'], 'times': i.get('times'), 'options': clean_options(i['task'], i.get('options'))}
                  for i in items],
        'round': 1, 'rounds': max(1, int(rounds or 1)), 'rest': bool(rest),
        'rest_at': next_rest_gap(rng) if rest else 0, 'guild_day': '', 'broken': '',
    }


def is_valid_run(run: Any) -> bool:
    """Whether a saved plan run has the fields every later step reads."""
    if not (isinstance(run, dict) and isinstance(run.get('name'), str)
            and type(run.get('round')) is int and type(run.get('rounds')) is int
            and isinstance(run.get('items'), list)):
        return False
    rest_at = run.get('rest_at', 0)
    if type(rest_at) is not int:
        return False
    retry_at = run.get('guild_retry_at', 0)
    if type(retry_at) not in (int, float) or not math.isfinite(retry_at):
        return False
    return all(
        isinstance(item, dict) and isinstance(item.get('task'), str)
        and (item.get('options') is None or isinstance(item.get('options'), dict))
        for item in run['items']
    )


def round_entries(run: dict[str, Any], *, now: datetime, rng: random.Random) -> list[dict[str, Any]]:
    """The tasks of the run's current round, as queue entries."""
    today = guild_day(now.astimezone(TZ)).isoformat()
    guild_waiting = run.get('guild_day') == today or now.timestamp() < run.get('guild_retry_at', 0)
    entries = []
    for index, item in enumerate(run['items']):
        try:
            spec = find_task(item['task'])
        except ValueError:
            # An older saved plan can still contain a retired task.
            continue
        if spec.key == 'guild' and guild_waiting:
            continue
        entries.append(dict(item, task=spec.key, options=dict(item.get('options') or {}), plan_index=index))
    # The break comes after `rest_at` completed rounds, i.e. before round rest_at + 1.
    if entries and run.get('rest') and run['round'] > run.get('rest_at', 0) > 0:
        entries[0]['options']['rest_s'] = rng.randint(*rest_range(rng.random()))
        run['rest_at'] = run['round'] - 1 + next_rest_gap(rng)
    return entries


def note_finished(run: dict[str, Any], item, *, now: datetime, guild_due: float | None = None) -> None:
    """Keep failures, the beaten guild day and the guild cooldown across plan rounds."""
    if item.status in BREAKING_STATUSES and not run.get('broken'):
        run['broken'] = f'「{item.task_name or item.task}」{"失败" if item.status == "failed" else "被停止"}'
    result = item.result or {}
    renewal = (result.get('details') or {}).get('guild_renewal')
    if item.task != 'guild':
        return
    if result.get('reason') == GUILD_ALREADY_BEATEN or renewal == 'no_targets':
        run['guild_day'] = guild_day(now.astimezone(TZ)).isoformat()
    elif guild_due is not None and renewal in ('cooldown', 'cooldown_unread'):
        run['guild_retry_at'] = guild_due
