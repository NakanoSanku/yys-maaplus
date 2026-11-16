"""Task logic, said in words: what a task is doing now and why, for the person checking a run.

The step log (narration.py) shows what happened: clicks, waits, outcomes. That is not enough
to judge whether a task does the right thing in the game; this adds the reasoning: which phase
the task is in and the rule it follows there, and each decision with the facts behind it.

Lines go to the run trace (event `logic.step`), so they appear in the console's log pane, in
run.jsonl and in a feedback bundle; on the CLI they are logged on `yys.logic`.
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger('yys.logic')


def explain(tick: Any, message: str, **fields: Any) -> None:
    """Record one line of task logic. Never fails the task: it is commentary only."""
    trace = getattr(getattr(tick, 'runtime', None), 'trace', None)
    logger.info('%s', message)
    if trace is None:
        return
    try:
        trace.write('logic.step', message=message, **fields)
    except Exception:  # noqa: BLE001 - a broken trace must not break the task
        logger.debug('logic trace write failed', exc_info=True)


class PhaseTeller:
    """Says each phase of a run once, when the run enters it (state machines with `run.phase`)."""

    def __init__(self, describe):
        self._describe = describe
        self._told: dict[int, Any] = {}

    def __call__(self, tick: Any, run: Any) -> None:
        phase = getattr(run, 'phase', None)
        if self._told.get(id(run), object()) is phase:
            return
        self._told = {id(run): phase}       # one live run per handler
        text = self._describe(run, phase)
        if text:
            explain(tick, text, phase=getattr(phase, 'name', str(phase)))
