"""Plans (组合方案): presets spelled out as visible queue items.

A plan is a preset with a round count. Applying it puts one round of ordinary tasks in the
queue as a group; when the round's last task ends, the next round is queued in its place.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import random
from typing import Any

from ..decisions import guild_day, rest_range, rest_rounds
from ..tasks import find_task, task_option_keys

# A plan keeps each task's supported choices and the plan's own rest marker.
PLAN_OPTIONS = {'rest_s'}
GUILD_ALREADY_BEATEN = 'guild target already defeated'
BREAKING_STATUSES = ('failed', 'cancelled')
TZ = timezone(timedelta(hours=8))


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


def round_entries(run: dict[str, Any], *, now: datetime, rng: random.Random) -> list[dict[str, Any]]:
    """The tasks of the run's current round, as queue entries."""
    today = guild_day(now.astimezone(TZ)).isoformat()
    entries = []
    for index, item in enumerate(run['items']):
        try:
            spec = find_task(item['task'])
        except ValueError:
            # An older saved plan can still contain a retired task.
            continue
        if spec.key == 'guild' and run.get('guild_day') == today:
            continue
        entries.append(dict(item, task=spec.key, options=dict(item.get('options') or {}), plan_index=index))
    # The break comes after `rest_at` completed rounds, i.e. before round rest_at + 1.
    if entries and run.get('rest') and run['round'] > run.get('rest_at', 0) > 0:
        entries[0]['options']['rest_s'] = rng.randint(*rest_range(rng.random()))
        run['rest_at'] = run['round'] - 1 + next_rest_gap(rng)
    return entries


def note_finished(run: dict[str, Any], item, *, now: datetime) -> None:
    """Fold one finished task into the run: a failure ends the loop, a beaten guild is skipped today."""
    if item.status in BREAKING_STATUSES and not run.get('broken'):
        run['broken'] = f'「{item.task_name or item.task}」{"失败" if item.status == "failed" else "被停止"}'
    if item.task == 'guild' and (item.result or {}).get('reason') == GUILD_ALREADY_BEATEN:
        run['guild_day'] = guild_day(now.astimezone(TZ)).isoformat()
