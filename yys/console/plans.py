"""Plans (组合方案): what used to be opaque composite tasks, spelled out as visible queue items.

A plan is a preset with a round count. Applying it puts one round of ordinary tasks in the
queue as a group; when the round's last task ends, the next round is queued in its place.
一键日常 and 一键绘卷 are seeded as two such plans, built from the device's configuration, so
their contents can be read (and the foster / schedule cut-ins work between their tasks).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import random
from typing import Any

from ..decisions.dungeons import rest_range, rest_rounds
from ..scroll import guild_day
from ..settings import Settings

DAILY_PLAN_ID = 'plan-daily'
SCROLL_PLAN_ID = 'plan-scroll'
# Adding the old composite task now applies the plan of the same name.
PLAN_FOR_TASK = {'daily': DAILY_PLAN_ID, 'scroll': SCROLL_PLAN_ID}
# Internal item options. `profile: scroll` runs 探索/个突/寮突 the way 一键绘卷 did (stop when the
# tickets are full, the scroll budgets); `rest_s` is the random break before a round.
INTERNAL_OPTIONS = frozenset({'profile', 'rest_s'})
GUILD_ALREADY_BEATEN = 'guild target already defeated'
BREAKING_STATUSES = ('failed', 'cancelled')
TZ = timezone(timedelta(hours=8))


def daily_plan(settings: Settings) -> dict[str, Any]:
    daily = settings.daily
    return {
        'id': DAILY_PLAN_ID, 'name': '一键日常', 'rounds': 1, 'rest': False, 'created_at': '',
        'description': '按顺序各执行一次。想增减内容，把队列调整好后「存为方案」即可。',
        'items': [{'task': key, 'times': None, 'options': {}} for key in daily.order if getattr(daily, key)],
    }


def scroll_plan(settings: Settings) -> dict[str, Any]:
    scroll = settings.scroll
    profile = {'profile': 'scroll'}
    items = [
        {'task': 'exploration', 'times': scroll.exploration_times, 'options': dict(profile)},
        {'task': 'personal', 'times': scroll.personal_times, 'options': dict(profile)},
    ]
    if scroll.guild:
        items.append({'task': 'guild', 'times': None, 'options': dict(profile)})
    return {
        'id': SCROLL_PLAN_ID, 'name': '一键绘卷', 'rounds': scroll.times, 'rest': scroll.random_rest,
        'created_at': '',
        'description': '探索攒突破券 → 个人突破用掉 →（寮突），循环多轮；每隔几轮随机休息几分钟。',
        'items': items,
    }


def seed_plans(settings: Settings) -> list[dict[str, Any]]:
    return [daily_plan(settings), scroll_plan(settings)]


def clean_options(options: Any) -> dict[str, Any]:
    return {key: value for key, value in dict(options or {}).items() if key in INTERNAL_OPTIONS}


def next_rest_gap(rng: random.Random) -> int:
    return rest_rounds(rng.randint(5, 10), rng.randint(5, 10))


def new_run(*, name: str, items: list[dict[str, Any]], rounds: int, rest: bool, device_id: str,
            schedule_id: str, rng: random.Random) -> dict[str, Any]:
    return {
        'name': name, 'device_id': device_id, 'schedule_id': schedule_id,
        'items': [{'task': i['task'], 'times': i.get('times'), 'options': clean_options(i.get('options'))}
                  for i in items],
        'round': 1, 'rounds': max(1, int(rounds or 1)), 'rest': bool(rest),
        'rest_at': next_rest_gap(rng) if rest else 0, 'guild_day': '', 'broken': '',
    }


def round_entries(run: dict[str, Any], *, now: datetime, rng: random.Random) -> list[dict[str, Any]]:
    """The tasks of the run's current round, as queue entries."""
    today = guild_day(now.astimezone(TZ)).isoformat()
    entries = [dict(item, options=dict(item.get('options') or {}), plan_index=index)
               for index, item in enumerate(run['items'])
               if not (item['task'] == 'guild' and run.get('guild_day') == today)]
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
