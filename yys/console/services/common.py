"""Shared console service records and built-in plans."""
from __future__ import annotations

from ...tasks import find_task
from typing import Any
import logging

# Built-in presets of removed tasks: dropped from saved data on load.
RETIRED_PRESET_IDS = frozenset({'preset-daily-oneclick', 'plan-daily', 'plan-scroll'})
from ...profiles import DAILY_COLLECTION_PLAN, profiles

DEFAULT_PRESETS = [template['plan'] for template in profiles()] + [DAILY_COLLECTION_PLAN]
logger = logging.getLogger('yys.console.service')
MANUAL_PENDING_HINT = '。该任务仍在原排队位置。'
def _known_task(key: Any) -> bool:
    try:
        find_task(str(key or ''))
    except ValueError:
        return False
    return True


def _with_reason(hold: dict[str, Any], reason: str) -> dict[str, Any]:
    updated = dict(hold)
    if hold.get('waiting_to_start') or str(hold.get('reason') or '').endswith(MANUAL_PENDING_HINT):
        reason += MANUAL_PENDING_HINT
    updated['reason'] = reason
    return updated


class QueueEditConflict(ValueError):
    """The requested change refers to a queue state that has changed."""


class _QueueEdit:
    """Result of one `ConsoleService._queue_edit`: the saved queue, as dictionaries."""
    __slots__ = ('snapshot',)

    def __init__(self) -> None:
        self.snapshot: list[dict[str, Any]] = []
