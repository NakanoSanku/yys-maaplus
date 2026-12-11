"""Shared worker lifecycle decorators, screenshots and scheduler hooks."""
from __future__ import annotations

from ...progress import task_counts
from ...roster_audit import preflight_warnings
from dataclasses import dataclass, field
from functools import wraps
from maaplus import TaskResult
from maaplus.scheduler import Scheduler
from typing import Any
import threading
from .. import worker as worker_bindings


def log_roster_audit(log, device_id, item, settings, state_root):
    warnings = preflight_warnings(settings, item.task, root=state_root)
    if warnings:
        log.append(device_id, level='WARNING', logger_name='yys.roster', task=item.task_name,
                   run_id=item.run_id, event='roster.audit', fields={'warnings': list(warnings)},
                   message='阵容体检 · ' + ' / '.join(warnings))


@dataclass
class _CapturedScreenshot:
    """The captured frame and cached encodings for its readers."""

    captured_at: str
    pixels: Any = None
    png: bytes | None = None
    jpeg: bytes | None = None
    _encode_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def encode(self, *, preview: bool) -> bytes:
        with self._encode_lock:
            if preview:
                if self.jpeg is None:
                    self.jpeg = worker_bindings.encode_screenshot_preview(self.pixels if self.png is None else self.png)
                return self.jpeg
            if self.png is None:
                self.png = worker_bindings.encode_screenshot_png(self.pixels)
                self.pixels = None
            return self.png


def update_progress(item, handler):
    # A guard can consume the tick before the task has observed anything.
    run = getattr(handler, 'last_run', None)
    if handler is None or (hasattr(handler, 'last_run') and run is None):
        return False
    done, target = task_counts(handler)
    checkpoint = item.resume_checkpoint or {}
    previous = checkpoint.get('completed', 0)
    progress = done + previous, checkpoint.get('target', target + previous if target is not None else None)
    confirmed = getattr(run, 'confirmed_challenge', None)
    selection_changed = confirmed != item.confirmed_challenge
    if progress == (item.completed, item.progress_target) and not selection_changed:
        return False
    item.completed, item.progress_target = progress
    if selection_changed:
        item.confirmed_challenge = confirmed.copy() if confirmed else None
    return True


def checkpoint_round(item, handler):
    update_progress(item, handler)
    prior = item.resume_checkpoint or {}
    run = getattr(handler, 'last_run', None)
    phase = getattr(getattr(run, 'phase', None), 'name', '')
    battles = getattr(run, 'stamina_battles', None)
    if battles is None:
        fights = max(item.completed - prior.get('completed', 0), getattr(run, 'victories', 0))
        in_flight = bool(getattr(getattr(run, 'active_battle', None), 'entered', False)
                         or phase in ('STARTING', 'BATTLE', 'SETTLEMENT'))
        battles = max(getattr(run, 'attacks', 0), fights + getattr(run, 'defeats', 0) + int(in_flight))
    checkpoint = {'completed': item.completed, 'battles': prior.get('battles', 0) + battles}
    if item.progress_target is not None:
        checkpoint['target'] = item.progress_target
    for key, attribute in (('points', 'cost'), ('uncertain_points', 'unconfirmed_cost'), ('defeats', 'defeats'),
                            ('tickets', 'ticket_battles'), ('bosses', 'boss_battles')):
        checkpoint[key] = prior.get(key, 0) + getattr(run, attribute, 0)
    checkpoint['dispatches'] = (prior.get('dispatches', 0) + len(getattr(run, 'dispatched', ()))
                                + int(bool(getattr(run, 'unconfirmed_cost', 0))))
    if prior.get('frozen_restarts'):
        checkpoint['frozen_restarts'] = prior['frozen_restarts']
    if prior.get('soul_capacity_boundary'):
        checkpoint['soul_capacity_boundary'] = prior['soul_capacity_boundary']
    return checkpoint


# ── 调度器包装 ──────────────────────────────────────────────────
# Instrument full MaaPlus ticks, including guards/navigation, and startup safe points.
#
# MaaPlus Scheduler has slots, so use a subclass with the same existing state instead
# of monkey-patching methods on the instance. No framework file is modified.

class ConsoleScheduler(Scheduler):
    @classmethod
    def wrap(cls, scheduler, *, tick_scope, on_started, on_frame, on_boundary):
        wrapped = cls.__new__(cls)
        for name in Scheduler.__slots__:
            setattr(wrapped, name, getattr(scheduler, name))
        wrapped._console_tick_scope = tick_scope
        wrapped._console_started = on_started
        wrapped._console_frame = on_frame
        wrapped._console_boundary = on_boundary
        return wrapped

    def _tick(self, task, execution):
        with self._console_tick_scope(task.name) as allowed:
            if not allowed:
                return TaskResult.CONTINUE
            try:
                result = super()._tick(task, execution)
            except Exception:
                # Stopping the native runtime can interrupt a screenshot or matcher in flight.
                # The worker owns the terminal status for stop and skip requests.
                with self._condition:
                    if not self._stop_requested:
                        raise
                return TaskResult.CONTINUE
        if result is TaskResult.YIELD:
            self._console_boundary(task.name)
        return result

    def _run_guards(self, task, tick, execution):
        self._console_frame(tick.image)
        return super()._run_guards(task, tick, execution)

    def run(self, *, on_started=None, **kwargs):
        def started():
            if on_started is not None:
                on_started()
            self._console_started()
        return super().run(on_started=started, **kwargs)


# ── 串行化 ──────────────────────────────────────────────────────
# Small serialization helpers for lifecycle requests (never hold them while joining).

def serialized_control(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        wait = kwargs.get('wait', False)
        if wait:
            kwargs = {**kwargs, 'wait': False}
        with self._control_lock:
            result = method(self, *args, **kwargs)
        if wait:
            self.join(kwargs.get('timeout'))
            return self.status_snapshot()['state']
        return result
    return call


def serialized_lifecycle(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._lifecycle_lock:
            if self._closed:
                raise RuntimeError('Console service is closed')
            return method(self, *args, **kwargs)
    return call


def serialized_config(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._config_lock:
            return method(self, *args, **kwargs)
    return call


# ── 工作线程 ────────────────────────────────────────────────────
