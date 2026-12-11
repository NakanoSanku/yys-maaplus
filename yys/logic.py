"""Structured task decisions, phase changes and confirmed outcomes."""
from functools import wraps
import logging

from maaplus import DONE, TaskFailedError

from .progress import task_counts


logger = logging.getLogger('yys.logic')
_COUNTERS = ('attacks', 'victories', 'settlements', 'give_ups')


class FailureReports:
    """Associate each task in a shared run with its latest diagnostic report."""

    def __init__(self, emit):
        self.emit = emit
        self.paths = {}
        self.skipped_paths = {}

    def __call__(self, *, event, task, fields, **entry):
        if event == 'task.started':
            self.paths.pop(task, None)
            self.skipped_paths.pop(task, None)
        elif event == 'task.failed' and fields.get('report_path'):
            self.paths[task] = str(fields['report_path'])
        elif event == 'task.skipped' and fields.get('report_path'):
            self.skipped_paths[task] = str(fields['report_path'])
        self.emit(event=event, task=task, fields=fields, **entry)

    def for_exception(self, trace, task, error):
        if isinstance(error, TaskFailedError):
            for failure in error.failures:
                if report := self.paths.get(failure.task_name):
                    return report
        if report := self.paths.get(task):
            return report
        # Startup and orchestration failures happen outside the MaaPlus scheduler.
        try:
            return str(trace.failure_report(task, error, attempts=1))
        except OSError:
            logger.warning('未能保存「%s」的失败报告', task, exc_info=True)
            return ''


def _write(tick, event, **fields):
    trace = getattr(getattr(tick, 'runtime', None), 'trace', None)
    if trace is None:
        return
    try:
        context = getattr(tick, 'context', None)
        trace.write(event, task=getattr(context, 'task_name', ''), **fields)
    except Exception:
        logger.debug('task trace write failed', exc_info=True)


def explain(tick, message, **fields):
    """Record the evidence behind an important decision."""
    _write(tick, 'logic.step', message=message, **fields)


def countdown(tick, seconds):
    _write(tick, 'task.countdown', remaining_seconds=seconds)


def scene_observed(tick, scene):
    _write(tick, 'navigation.scene', scene=scene)


def profile_anomaly(tick, kind, scene):
    _write(tick, 'profile.anomaly', kind=kind, scene=scene)


def preset_observed(tick, step):
    _write(tick, 'preset.observed', step=step)


def _outcome(handler, run, progress):
    result = getattr(handler, 'result', None)
    status = getattr(getattr(result, 'status', None), 'value', 'completed')
    reason = (getattr(result, 'reason', '') or getattr(run, 'reason', '')
              or getattr(run, 'finish_reason', ''))
    details = getattr(result, 'details', {})
    progress = {**progress, **{key: details[key] for key in _COUNTERS if key in details}}
    progress.update({key: True for key in ('goal_met', 'previewed') if details.get(key) is True})
    return {'status': {'completed': 'done', 'not ported': 'skipped', 'interrupted': 'cancelled'}.get(status, status),
            'reason': reason, **progress}


def _observe(tick, handler, state, outcome):
    run = getattr(handler, 'last_run', None)
    phase = getattr(run, 'phase', None)
    name = getattr(phase, 'name', None) or getattr(phase, '__name__', None) or phase
    if name in ('battle', 'find_target') and (battle_phase := tick.state.get('battle_phase')):
        name = f'{name}.{battle_phase}'
    if name and name not in ('FINISHED', 'DONE') and name != state.get('phase'):
        state['phase'] = name
        _write(tick, 'task.phase', phase=name)
    completed, target = task_counts(handler)
    progress = {'completed': completed, 'target': target,
                **{key: getattr(run, key) for key in _COUNTERS if hasattr(run, key)}}
    if outcome is DONE:
        # The scheduler still checks its own deadline before accepting DONE.
        _write(tick, 'task.outcome', **_outcome(handler, run, progress))
    elif run is not None and progress != state.get('progress'):
        state['progress'] = progress
        _write(tick, 'task.progress', **progress)


def traced_handler(handler):
    """Observe a task through the same registration path for CLI and console runs."""
    key = object()

    @wraps(handler)
    def run(tick):
        if getattr(getattr(tick, 'runtime', None), 'trace', None) is None:
            return handler(tick)
        outcome = None
        try:
            outcome = handler(tick)
            return outcome
        finally:
            try:
                _observe(tick, handler, tick.state.setdefault(key, {}), outcome)
            except Exception:
                logger.debug('task observation failed', exc_info=True)

    return run
