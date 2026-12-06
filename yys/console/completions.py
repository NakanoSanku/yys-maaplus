"""What a finished queue task means afterwards: its push notice and its countdown renewal.

A completion record is the saved outbox entry of one finished task:
`{'entry': <queue item dict + device fields>, 'history_pending', 'destination', 'sending'}`
plus `renewal_pending` while its countdown has not been turned into a schedule yet.
"""
from __future__ import annotations

import math
from typing import Any

from ..notifications import TaskNotice, missing_barrier_card_types
from .models import QueueItem

COUNTDOWN_TASKS = ('foster', 'barrier_card', 'guild')
# 阴阳寮突破 outcomes whose next attempt time is known without a countdown reading.
GUILD_WAIT_OUTCOMES = ('no_targets', 'cooldown_unread', 'evening', 'scan_limit')


def load_completion(saved: Any) -> dict[str, Any] | None:
    """A saved completion record with every field later code reads; None if unusable."""
    try:
        entry = saved['entry']
        entry = {**QueueItem.from_dict(entry).to_dict(), 'device_id': '', 'device_name': '', **entry}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    return {**saved, 'entry': entry, 'history_pending': bool(saved.get('history_pending')),
            'destination': str(saved.get('destination') or ''), 'sending': bool(saved.get('sending'))}


def completion_notice(entry: dict[str, Any]) -> TaskNotice | None:
    """The push message for a finished task, or None when its outcome is not announced."""
    result = entry['result'] or {}
    details = result.get('details') or {}
    missing_cards = ()
    if entry['task'] == 'barrier_card' and entry['status'] == 'skipped' and not entry['error']:
        missing_cards = missing_barrier_card_types(details)
    if entry['status'] not in ('done', 'failed') and not missing_cards:
        return None
    goal_met = entry['status'] == 'done' and details.get('goal_met') is True
    previewed = entry['status'] == 'done' and details.get('previewed') is True
    return TaskNotice(task_name=entry['task_name'], status=entry['status'], finished_at=entry['finished_at'],
                      task_key=entry['task'], previewed=previewed,
                      completed=None if previewed else entry['completed'],
                      target=None if goal_met or previewed else entry['progress_target'],
                      device_name=entry['device_name'], run_id=entry['run_id'], missing_card_types=missing_cards,
                      reason=result.get('reason', '') if goal_met or previewed else '')


def countdown_due(entry: dict[str, Any]) -> float | None:
    """When a countdown task reported it can run again (epoch seconds), if that reading is trusted."""
    if entry['task'] not in COUNTDOWN_TASKS or entry['status'] not in ('done', 'skipped') or entry['error']:
        return None
    details = (entry['result'] or {}).get('details') or {}
    due = details.get('next_due')
    if type(due) not in (int, float) or not math.isfinite(due) or due <= 0:
        return None
    if entry['task'] == 'guild':
        renewal = details.get('guild_renewal')
        if renewal in GUILD_WAIT_OUTCOMES:
            return due
        if renewal != 'cooldown':
            return None
    # A countdown is only trusted when two consecutive readings agreed.
    readings = details.get('readings')
    if (isinstance(readings, list) and len(readings) == 2
            and all(isinstance(reading, str) and reading.strip() for reading in readings)):
        return due
    return None
