"""Aggregate the console's saved queue results by local completion date."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache
import re
from typing import Any

from .models import TERMINAL_QUEUE_STATUSES, queue_outcome

HISTORY_STATS_DAYS = (1, 7, 30)

_TIMESTAMP = re.compile(
    r'\d{4}[-/]\d{2}[-/]\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?'
    r'|\d{2}:\d{2}:\d{2}(?:[.,]\d+)?',
    re.IGNORECASE,
)
_RUN_ID_LABEL = r'(?:(?<![a-z0-9_])run[\s_-]*id|运行编号)'
_RUN_ID = re.compile(
    rf'{_RUN_ID_LABEL}\s*[:=：#]\s*[\w-]+'
    rf'|(?:{_RUN_ID_LABEL}\s+)?(?<![a-z0-9])[a-f0-9]{{8}}(?:-[a-f0-9]{{4}}){{3}}-[a-f0-9]{{12}}(?![a-z0-9])'
    rf'|(?:{_RUN_ID_LABEL}\s+)?(?<![a-z0-9])(?=[a-f0-9]*[a-f])[a-f0-9]{{8,64}}(?![a-z0-9])',
    re.IGNORECASE | re.ASCII,
)
_NUMBER = re.compile(r'[+-]?\d+(?:[.,]\d+)*')
_EMPTY_BRACKETS = re.compile(r'\[\s*\]|\(\s*\)|【\s*】')


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ''


@lru_cache(maxsize=512)
def _normalize_reason(reason: str, run_id: str) -> str:
    reason = _TIMESTAMP.sub(' ', reason)
    reason = _RUN_ID.sub(' ', reason)
    if run_id and run_id in reason:
        reason = re.sub(
            rf'(?:{_RUN_ID_LABEL}\s+)?(?<![a-zA-Z0-9]){re.escape(run_id)}(?![a-zA-Z0-9])', ' ', reason,
            flags=re.IGNORECASE,
        )
    reason = _EMPTY_BRACKETS.sub(' ', reason)
    reason = _NUMBER.sub('…', reason)
    return ' '.join(reason.split()).strip(' ,，:：;；-—|…')


def failure_group(record):
    result = record.get('result') or {}
    return _normalize_reason(_text(record.get('error')) or _text(result.get('reason')), _text(record.get('run_id')))


def _fast_median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) & 1 else (ordered[mid - 1] + ordered[mid]) * 0.5


def _local_timestamp(value: object, to_local: Callable[[datetime], datetime]) -> datetime | None:
    value = _text(value)
    if len(value) <= 10:
        return None
    try:
        iso = value[:-1] + '+00:00' if value.endswith('Z') else value
        return to_local(datetime.fromisoformat(iso))
    except (ValueError, OverflowError, OSError):
        return None


@dataclass
class _TaskStats:
    name: str
    runs: int = 0
    successes: int = 0
    durations: list[float] = field(default_factory=list)
    counted_seconds: float = 0
    completed: int = 0


@dataclass
class _FailureStats:
    reason: str
    last_at: datetime
    count: int = 0


def aggregate_history_stats(
    records: Iterable[object], *, days: int, now: datetime,
    to_local: Callable[[datetime], datetime], device_id: str = '',
) -> dict[str, Any]:
    """Compute stats without I/O. The caller supplies the clock and local-time conversion."""
    if type(days) is not int or days not in HISTORY_STATS_DAYS:
        raise ValueError('days 必须是 1、7 或 30')
    today = to_local(now).date()
    dates = [today - timedelta(days=offset) for offset in reversed(range(days))]
    daily = {
        day: {'date': day.isoformat(), 'runs': 0, 'duration_seconds': 0.0}
        for day in dates
    }
    outcomes: Counter[str] = Counter()
    tasks: dict[str, _TaskStats] = {}
    failures: dict[tuple[str, str], _FailureStats] = {}
    ts_cache: dict[str, tuple[datetime, float] | None] = {}

    def parse_local(raw: object) -> tuple[datetime, float] | None:
        if not isinstance(raw, str):
            return None
        cached = ts_cache.get(raw)
        if cached is not None or raw in ts_cache:
            return cached
        dt = _local_timestamp(raw, to_local)
        if dt is None:
            ts_cache[raw] = None
            return None
        try:
            epoch = dt.timestamp()
        except (ValueError, OverflowError, OSError):
            ts_cache[raw] = None
            return None
        pair = (dt, epoch)
        if len(ts_cache) < 2048:
            ts_cache[raw] = pair
        return pair

    for record in records:
        if not isinstance(record, dict) or (device_id and record.get('device_id') != device_id):
            continue
        result = record.get('result')
        outcome = queue_outcome(_text(record.get('status')), result)
        if outcome not in TERMINAL_QUEUE_STATUSES:
            continue
        finished_pair = parse_local(record.get('finished_at'))
        if finished_pair is None:
            continue
        finished, finished_ts = finished_pair
        day = daily.get(finished.date())
        if day is None:
            continue

        day['runs'] += 1
        outcomes[outcome] += 1
        started_pair = parse_local(record.get('started_at'))
        elapsed = finished_ts - started_pair[1] if started_pair is not None else -1
        if elapsed >= 0:
            day['duration_seconds'] += elapsed

        task = _text(record.get('task'))
        if not task:
            continue
        task_name = _text(record.get('task_name'))
        stats = tasks.get(task)
        if stats is None:
            stats = _TaskStats(task_name or task)
            tasks[task] = stats
        if task_name and stats.name == task:
            stats.name = task_name
        stats.runs += 1
        stats.successes += outcome == 'done'
        if elapsed >= 0:
            stats.durations.append(elapsed)
            completed = record.get('completed')
            details = result.get('details') if isinstance(result, dict) else None
            previewed = isinstance(details, dict) and details.get('previewed') is True
            if type(completed) is int and completed > 0 and not previewed:
                stats.counted_seconds += elapsed
                stats.completed += completed

        if outcome == 'failed':
            result_reason = _text(result.get('reason')) if isinstance(result, dict) else ''
            reason = _normalize_reason(_text(record.get('error')) or result_reason, _text(record.get('run_id')))
            if not reason:
                continue
            key = (task, reason.casefold())
            failure = failures.get(key)
            if failure is None:
                failure = _FailureStats(reason, finished)
                failures[key] = failure
            failure.count += 1
            if finished_ts > failure.last_at.timestamp():
                failure.reason, failure.last_at = reason, finished

    runs = sum(outcomes.values())
    top_failures = sorted(
        failures.items(),
        key=lambda entry: (-entry[1].count, -entry[1].last_at.timestamp(), entry[0]),
    )[:10]
    return {
        'overview': {
            'runs': runs, 'done': outcomes['done'], 'failed': outcomes['failed'],
            'skipped': outcomes['skipped'], 'cancelled': outcomes['cancelled'],
            'success_rate': outcomes['done'] / runs if runs else None,
            'duration_seconds': sum(day['duration_seconds'] for day in daily.values()),
        },
        'tasks': [
            {
                'task': task, 'task_name': stats.name, 'runs': stats.runs, 'success_rate': stats.successes / stats.runs,
                'average_seconds': sum(stats.durations) / len(stats.durations) if stats.durations else None,
                'median_seconds': _fast_median(stats.durations) if stats.durations else None,
                'average_unit_seconds': stats.counted_seconds / stats.completed if stats.completed else None,
            }
            for task, stats in tasks.items()
        ],
        'daily': list(daily.values()),
        'failures': [
            {
                'task': task, 'task_name': tasks[task].name, 'reason': failure.reason,
                'count': failure.count, 'last_at': failure.last_at.isoformat(),
            }
            for (task, _), failure in top_failures
        ],
    }
