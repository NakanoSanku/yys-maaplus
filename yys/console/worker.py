"""Dedicated per-device worker built on MaaPlus InstanceManager."""

from __future__ import annotations

import threading
import time
from collections import deque
from contextlib import contextmanager, ExitStack
from copy import copy
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import partial, wraps
from pathlib import Path
from typing import Any, Callable
from maaplus import InstanceManager, TaskFailedError, TaskResult, TaskStatus
from maaplus.path import linear
from maaplus.scheduler import Scheduler
from ..bootstrap import (
    DeviceLeaseBusy, QueueConnectionCache, QueueResourceCache, _build_app, device_lease, resolve_device_identity,
)
from ..diagnostics import check_manual_resume, install_live_observer
from ..narration import friendly_error
from ..persistence import initialize_device_state, journal_scope
from ..progress import task_counts
from ..settings import Settings
from ..tasks import CUT_IN_KEYS, find_task, INTERRUPT_PRIORITY, register_tasks, task_option_keys
from .config_store import prepare_task_settings, record_task_parameters, validate_toml_text
from .paths import config_path as resolve_config_path
from .device_input import DeviceInput, DeviceInputConflict, DeviceInputRateLimited, IdleInputFn, TapInput
from .discovery import adb_idle_capture, adb_idle_input
from .logs import (
    bind_device_thread,
    ConsoleTraceSession,
    DeviceLogStore,
    EventBroadcaster,
    exception_log_fields,
    log_context,
    unbind_device_threads,
)
from .models import DeviceConfig, now_dt, now_iso, QueueItem, queue_outcome
from .paths import validate_adb_path
from .pool import (
    encode_screenshot_png,
    encode_screenshot_preview,
    SkipTaskInterrupt,
)
from .safety import require_config_approval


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
                    self.jpeg = encode_screenshot_preview(self.pixels if self.png is None else self.png)
                return self.jpeg
            if self.png is None:
                self.png = encode_screenshot_png(self.pixels)
                self.pixels = None
            return self.png


def update_progress(item, handler):
    # A guard can consume the tick before the task has observed anything.
    run = getattr(handler, 'last_run', None)
    if handler is None or (hasattr(handler, 'last_run') and run is None):
        return False
    progress = task_counts(handler)
    confirmed = getattr(run, 'confirmed_challenge', None)
    selection_changed = confirmed != item.confirmed_challenge
    if progress == (item.completed, item.progress_target) and not selection_changed:
        return False
    item.completed, item.progress_target = progress
    if selection_changed:
        item.confirmed_challenge = confirmed.copy() if confirmed else None
    return True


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

class DeviceWorker:
    """Dedicated single-thread worker executing one device's queue via InstanceManager."""

    # How long start() waits for a manual tap or swipe to finish before refusing.
    MANUAL_INPUT_START_WAIT = 5.0

    def __init__(
        self,
        device: DeviceConfig,
        *,
        workspace_dir: Path,
        fleet: InstanceManager,
        log_store: DeviceLogStore,
        broadcaster: EventBroadcaster,
        pop_next_item: Callable[[str], QueueItem | None],
        on_item_updated: Callable[[str, QueueItem, bool], None],
        on_item_finished: Callable[[str, QueueItem], None],
        app_builder: Callable[..., Any] | None = None,
        idle_capture_fn: Callable[[DeviceConfig, Path], bytes] | None = None,
        idle_input_fn: IdleInputFn | None = None,
        identity_resolver: Callable[[DeviceConfig], str] | None = None,
    ) -> None:
        self._device = device
        self._workspace_dir = workspace_dir
        self._fleet = fleet
        self._log_store = log_store
        self._broadcaster = broadcaster
        self._pop_next_item = pop_next_item
        self._on_item_updated = on_item_updated
        self._on_item_finished = on_item_finished
        self._app_builder = app_builder
        self._idle_capture_fn = idle_capture_fn
        self._idle_input_fn = idle_input_fn or adb_idle_input
        self._identity_resolver = identity_resolver or (lambda dev: resolve_device_identity(dev.serial, dev.adb_path))

        self._lock = threading.Lock()
        self._control_lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._tick_lock = threading.Lock()
        self._screenshot_lock = threading.RLock()
        self._state = 'idle'
        self._last_error = ''
        self._current_item: QueueItem | None = None
        self._cut_in_item: QueueItem | None = None
        self._current_phase: str | None = None
        self._current_preset_step: str | None = None
        self._current_step: str | None = None
        self._active_app: Any = None
        self._raw_screenshot_fn: Callable[[], Any] | None = None
        self._task_frame: tuple[Any, datetime] | None = None
        self._progress_reader: Any = None
        # Cut-in runs inside the running task. Lock order: _interrupt_lock, then
        # the worker lock or the service lock, never the other way round.
        self._interrupt_lock = threading.RLock()
        self._injectable: dict[str, Any] | None = None
        self._interrupt: dict[str, Any] | None = None
        self._waiting_interrupts: deque[tuple[str, Callable[[], bool]]] = deque()
        self._interrupt_names: set[str] = set()
        self._active_config: tuple[Any, str, Settings] | None = None
        self._in_tick = False
        self._stop_requested = False
        self._skip_requested = False
        self._cut_in_skip_requested = False
        self._manual_hold_requested = False
        self._pause_requested = False
        self._thread: threading.Thread | None = None
        self._resource_cache: QueueResourceCache | None = None
        self._closed = False
        self._last_screenshot: _CapturedScreenshot | None = None
        self._last_input_at: float | None = None
        self._manual_input_in_progress = False

    def interrupt(self, key: str, claim: Callable[[str], QueueItem | None], *, times: int | None = None,
                  options: dict[str, Any] | None = None) -> bool:
        """Keep the queue item pending until the running task yields a round boundary."""
        with self._interrupt_lock:
            with self._lock:
                device_id = self._device.id
                if self._manual_input_in_progress:
                    accepted = False
                    task_name, run_id = '', ''
                    message = '设备正在手动操作，插队任务保留在队列中'
                else:
                    current = self._current_item
                    if (current is None or key not in CUT_IN_KEYS or current.task == key or self._device.safe_mode
                            or self._stop_requested or self._skip_requested):
                        return False
                    retry = partial(self._submit_interrupt, key, claim, times=times, options=options)
                    self._waiting_interrupts.append((current.run_id, retry))
                    if current.task not in ('liudao', 'liudao_jue'):
                        return True
                    accepted = True
                    task_name, run_id = find_task(key).name, current.run_id
                    message = f'「{task_name}」已到点，将在「{current.task_name}」本轮结束后插队'
            self._log_store.append(device_id, logger_name='yys.console', task=task_name, kind='step',
                                   event='task.cut_in.waiting', run_id=run_id, message=message)
            return accepted

    def _submit_interrupt(self, key, claim, *, times, options):
        with self._interrupt_lock:
            with self._lock:
                tasks, current, config = self._injectable, self._current_item, self._active_config
                scheduler = self._active_app.scheduler if self._active_app is not None else None
                if (current is None or self._stop_requested or self._skip_requested or self._pause_requested
                        or config is None or scheduler is None or tasks is None or key not in tasks):
                    return False
                handle, handler = tasks[key]
                host_name, run_id = current.task_name, current.run_id
            # The same gates a queued run passes: risky switches of this task must be approved,
            # and the requested count must be something this handler can honour.
            previous_settings = getattr(handler, 'settings', None)
            task_settings = previous_settings
            try:
                effective = config[2]
                if task_option_keys(key):
                    effective, _ = prepare_task_settings(config[2], find_task(key), times, options=options)
                    task_settings = getattr(effective, key)
                require_config_approval(config[0], config[1], effective, key)
            except ValueError:
                return False
            if times is not None and hasattr(task_settings, 'times'):
                task_settings = replace(task_settings, times=times)
            elif times not in (None, 1):
                return False
            item = claim(run_id)
            if item is None:
                return False
            item.run_parameters = record_task_parameters(key, task_settings)
            if hasattr(handler, 'last_run'):
                handler.last_run = None
            if task_settings is not previous_settings:
                handler.settings = task_settings
            if key == 'guild':
                handler.automatic = bool(item.schedule_id)
            # Scheduler tasks are immutable and tracked by object: a copy with the cut-in priority
            # keeps the name (guards key on it) and the handler, and outranks the running task.
            task = handle.task
            if task.priority < INTERRUPT_PRIORITY:
                task = replace(task, priority=INTERRUPT_PRIORITY)
            if task is not handle.task:
                handle = type(handle)(handle.scheduler, task)
            entry = {'item': item, 'handle': handle, 'handler': handler, 'submitted': False}
            self._interrupt = entry
            self._interrupt_names.add(handle.task.name)
            with self._lock:
                current.status = 'paused'
        try:
            handle.submit()
            with self._interrupt_lock, self._lock:
                entry['submitted'] = True
                self._cut_in_item = item
                self._current_phase = self._current_preset_step = self._current_step = None
        except Exception as exc:  # the run ended in between: the item goes back to the queue
            self._log_store.append(self._device.id, level='WARNING', logger_name='yys.console',
                                   task=item.task_name, run_id=item.run_id,
                                   message=f'插队没有成功，改为排队执行: {exc}')
            self._settle_interrupt(final=True)
            return False
        self._log_store.append(
            self._device.id, logger_name='yys.console', task=item.task_name, kind='step', event='task.cut_in',
            run_id=item.run_id, message=f'「{item.task_name}」到点，在「{host_name}」轮次间隙插队，完成后回到「{host_name}」继续')
        self._notify_item(self._device.id, item)
        self._emit_state()
        return True

    def _rest(self, device_id: str, item: QueueItem, seconds: int) -> None:
        """The random break between plan rounds; stop and skip end it at once."""
        self._log_store.append(device_id, logger_name='yys.console', kind='step', event='plan.rest',
                               task=item.group_name or item.task_name, run_id=item.run_id,
                               message=f'随机休息 {seconds} 秒后继续')
        import time
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            with self._lock:
                if self._stop_requested or self._skip_requested:
                    raise SkipTaskInterrupt()
            time.sleep(min(0.2, max(0.0, deadline - time.monotonic())))

    def _settle_interrupt(self, *, final: bool = False) -> None:
        """Record the cut-in task's outcome once it ends; at the end of the run, requeue it if it never ran."""
        with self._interrupt_lock:
            entry = self._interrupt
            if entry is None:
                return
            item, handle, handler = entry['item'], entry['handle'], entry['handler']
            status = handle.status if entry['submitted'] else None
            if status in (TaskStatus.DONE, TaskStatus.FAILED, TaskStatus.CANCELLED):
                failure = handle.failure
                result = getattr(handler, 'result', None)
                update_progress(item, handler)
                if result is not None and hasattr(result, 'json'):
                    item.result = result.json()
                task_failed = getattr(getattr(result, 'status', None), 'name', '') == 'FAILED'
                with self._lock:
                    skipped = self._skip_requested or self._cut_in_skip_requested
                    stopped = self._stop_requested
                    self._cut_in_skip_requested = False
                if skipped:
                    item.status, item.error = 'skipped', 'skipped by user'
                elif stopped or status is TaskStatus.CANCELLED:
                    item.status, item.error = 'cancelled', 'stopped by user'
                elif failure is not None:
                    item.status, item.error = 'failed', str(failure.error)
                elif task_failed:
                    item.status, item.error = 'failed', getattr(result, 'reason', '') or 'task failed'
                else:
                    item.status = queue_outcome('done', item.result)
                if item.status == 'failed':
                    item.report_path = handle.scheduler.trace.reports.paths.get(handle.task.name, '')
                elif item.status == 'skipped':
                    item.report_path = handle.scheduler.trace.reports.skipped_paths.get(handle.task.name, '')
                item.finished_at = now_iso()
                self._interrupt = None
                manual_hold = item.manual_input_required
                with self._lock:
                    self._cut_in_item = None
                    self._current_phase = self._current_preset_step = self._current_step = None
                    app = self._active_app if manual_hold else None
                    if manual_hold:
                        self._manual_hold_requested = True
                if manual_hold and app is not None:
                    try:
                        self._fleet.stop(self._device.id, wait=False)
                    except Exception:
                        app.stop()
                self._notify_item(self._device.id, item, finished=True)
            elif final:
                item.status, item.started_at, item.run_id = 'pending', '', ''
                item.completed, item.progress_target = 0, None
                item.confirmed_challenge = None
                item.run_parameters = None
                self._interrupt = None
                with self._lock:
                    self._cut_in_item = None
                self._notify_item(self._device.id, item)

    def _retry_waiting_interrupt(self, run_id: str) -> None:
        with self._interrupt_lock:
            with self._lock:
                if self._pause_requested or self._stop_requested or self._skip_requested:
                    return
            while self._interrupt is None and self._injectable is not None and self._waiting_interrupts:
                owner, retry = self._waiting_interrupts.popleft()
                if owner != run_id:
                    continue
                try:
                    if retry():
                        return
                except OSError:
                    # Queue writes are rolled back. Retry from the next host tick
                    # without turning a persistence failure into a host failure.
                    if self._interrupt is None:
                        self._waiting_interrupts.appendleft((owner, retry))
                    return

    def update_device(self, device: DeviceConfig) -> None:
        with self._lock:
            self._device = device

    def status_snapshot(self) -> dict[str, Any]:
        with self._lock:
            active = self._cut_in_item or self._current_item
            current = active.to_dict() if active else None
            screenshot = self._last_screenshot
            return {
                'device_id': self._device.id,
                'state': self._state,
                'last_error': self._last_error,
                'current_item': current,
                'current_phase': self._current_phase if current else None,
                'current_preset_step': self._current_preset_step if current else None,
                'current_step': self._current_step if current else None,
                'has_screenshot': screenshot is not None,
                'last_screenshot_at': screenshot.captured_at if screenshot is not None else '',
                'connection': 'connected' if self._active_app is not None else 'disconnected',
            }

    def cached_screenshot(self, *, preview: bool = False) -> tuple[bytes | None, str]:
        with self._lock:
            screenshot = self._last_screenshot
        if screenshot is None:
            return None, ''
        return screenshot.encode(preview=preview), screenshot.captured_at

    def _clear_active_task_locked(self) -> None:
        self._active_app = None
        self._current_item = None
        self._cut_in_item = None
        self._current_phase = None
        self._current_preset_step = None
        self._current_step = None
        self._raw_screenshot_fn = None
        self._task_frame = None
        self._progress_reader = None

    def _apply_stop_outcome_locked(self, item: QueueItem) -> bool:
        if self._skip_requested:
            item.status, item.error = 'skipped', 'skipped by user'
            return True
        if self._manual_hold_requested:
            item.status, item.error = 'cancelled', '插队任务需要手动处理，已暂停队列'
            return True
        if self._stop_requested:
            item.status, item.error = 'cancelled', 'stopped by user'
            return True
        return False

    def _emit_state(self) -> None:
        self._broadcaster.publish({'type': 'device_state', **self.status_snapshot()})

    def _set_state(self, new_state: str, *, error: str | None = None) -> None:
        with self._lock:
            self._state = new_state
            if error is not None:
                self._last_error = error
        self._emit_state()

    def _require_idle_input_finished_locked(self) -> None:
        if self._manual_input_in_progress:
            raise DeviceInputConflict('设备正在手动操作，请稍候再启动任务')

    def start(self) -> bool:
        with self._lock:
            if self._closed:
                raise RuntimeError('Worker is closed')
            if not self._device.enabled:
                raise RuntimeError('设备已禁用，请先启用设备')
            # A manual tap lasts well under a second. Waiting it out keeps a scheduled start
            # that fires meanwhile from being dropped; only a stuck ADB call is refused.
            self._condition.wait_for(lambda: not self._manual_input_in_progress, timeout=self.MANUAL_INPUT_START_WAIT)
            self._require_idle_input_finished_locked()
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop_requested = False
            self._skip_requested = False
            self._cut_in_skip_requested = False
            self._manual_hold_requested = False
            self._pause_requested = False
            self._last_error = ''
            self._state = 'starting'
            if self._resource_cache is None:
                self._resource_cache = QueueResourceCache()
            thread = threading.Thread(
                target=self._run_loop,
                args=(self._resource_cache,),
                name=f'yys-worker-{self._device.id}',
                daemon=True,
            )
            self._thread = thread
            thread.start()
        self._emit_state()
        return True

    def pause(self) -> str:
        item_copy = None
        emit_final = False
        with self._control_lock:
            with self._lock:
                if self._state in ('idle', 'error', 'stopping'):
                    return self._state
                if self._state == 'paused':
                    return 'paused'
                self._pause_requested = True
                app = self._active_app
                in_tick = self._in_tick
                self._state = 'pausing'
            self._emit_state()
            if app is not None:
                try:
                    self._fleet.pause(self._device.id)
                except Exception:
                    app.pause()
                if not in_tick and getattr(app, 'running', False) and getattr(app, 'paused', False):
                    with self._lock:
                        if self._pause_requested and not self._stop_requested and not self._in_tick:
                            self._state = 'paused'
                            active = self._cut_in_item or self._current_item
                            if active is not None and active.status == 'running':
                                active.status = 'paused'
                                item_copy = active
                    emit_final = True
        if item_copy is not None:
            self._notify_item(self._device.id, item_copy)
        if emit_final:
            self._emit_state()
        return self.status_snapshot()['state']

    def resume(self) -> str:
        item_copy = None
        with self._control_lock:
            with self._lock:
                if self._state not in ('pausing', 'paused'):
                    return self._state
                self._pause_requested = False
                app = self._active_app
                self._state = 'running' if app is not None and app.running else 'starting'
                active = self._cut_in_item or self._current_item
                if active is not None and active.status == 'paused':
                    active.status = 'running'
                    item_copy = active
            if app is not None:
                try:
                    self._fleet.resume(self._device.id)
                except Exception:
                    app.resume()
        if item_copy is not None:
            self._notify_item(self._device.id, item_copy)
        self._emit_state()
        return self.status_snapshot()['state']

    @serialized_control
    def stop(self, *, wait: bool = False, timeout: float | None = None) -> str:
        with self._lock:
            thread = self._thread
            if thread is None or not thread.is_alive():
                self._stop_requested = False
                self._pause_requested = False
                self._state = 'idle'
                return 'idle'
            self._stop_requested = True
            self._pause_requested = False
            app = self._active_app
            self._state = 'stopping'
        self._emit_state()
        if app is not None:
            try:
                self._fleet.stop(self._device.id, wait=False)
            except Exception:
                app.stop()
        if wait and thread is not None:
            thread.join(timeout=timeout)
        return self.status_snapshot()['state']

    @serialized_control
    def skip_current(self) -> bool:
        cut_in_handle = None
        resume_for_cut_in = False
        app = None
        with self._interrupt_lock:
            entry = self._interrupt
            with self._lock:
                if self._thread is None or not self._thread.is_alive():
                    return False
                if self._current_item is None or self._current_item.status not in ('running', 'paused'):
                    return False
                if entry is not None and entry.get('submitted') and self._cut_in_item is not None:
                    cut_in_handle = entry['handle']
                    self._cut_in_skip_requested = True
                    resume_for_cut_in = self._pause_requested
                    self._pause_requested = False
                    app = self._active_app
                else:
                    self._skip_requested = True
                    self._pause_requested = False
                    app = self._active_app
        if cut_in_handle is not None:
            cut_in_handle.cancel()
            if resume_for_cut_in and app is not None:
                try:
                    self._fleet.resume(self._device.id)
                except Exception:
                    app.resume()
            return True
        if app is not None:
            try:
                self._fleet.stop(self._device.id, wait=False)
            except Exception:
                app.stop()
        return True

    def join(self, timeout: float | None = None) -> None:
        with self._lock:
            thread = self._thread
        if thread is not None:
            thread.join(timeout=timeout)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            # An active thread owns its reference until it exits.
            self._resource_cache = None
        self.stop(wait=False)

    @contextmanager
    def _idle_captures(self, device: DeviceConfig):
        with device_lease(self._identity_resolver(device)):
            yield partial(self._idle_capture_fn or adb_idle_capture, device, self._workspace_dir)

    @contextmanager
    def check_manual_resume(self):
        """Keep the screenshot lock through the caller's decision to resume."""
        with self._lock:
            self._require_idle_input_finished_locked()
        with self._screenshot_lock:
            with self._lock:
                if self._closed or self._state not in ('idle', 'error'):
                    raise RuntimeError('设备正在结束当前任务，请稍候再继续')
                device = self._device
                if self._resource_cache is None:
                    self._resource_cache = QueueResourceCache()
                resources = self._resource_cache
            with self._idle_captures(device) as capture:
                observed = check_manual_resume(capture, resource_loader=resources)
            yield observed

    def _require_manual_input_state_locked(self) -> None:
        if self._closed:
            raise DeviceInputConflict('设备已关闭，请刷新设备列表')
        if self._state not in ('idle', 'error', 'paused') or self._stop_requested or self._skip_requested:
            raise DeviceInputConflict('任务运行中，先暂停再手动操作')
        if (self._state == 'paused') != (self._active_app is not None):
            raise DeviceInputConflict('画面正忙')

    def send_input(self, gesture: DeviceInput) -> dict[str, Any]:
        # Measure arrivals before a previous input's screenshot delay can space them out.
        requested_at = time.monotonic()
        with self._screenshot_lock:
            with self._lock:
                self._require_manual_input_state_locked()
                if self._last_input_at is not None and requested_at - self._last_input_at < 0.150:
                    raise DeviceInputRateLimited('手动操作过于频繁，请稍后再试')
                app, device = self._active_app, self._device

            # Identity lookup may acquire the service lock. Do it before the final worker gate.
            identity = self._identity_resolver(device) if app is None else None
            idle_input_reserved = False
            try:
                with ExitStack() as locks:
                    if app is not None:
                        if not self._tick_lock.acquire(blocking=False):
                            raise DeviceInputConflict('画面正忙')
                        locks.callback(self._tick_lock.release)
                    with self._lock:
                        self._require_manual_input_state_locked()
                        if self._device is not device or self._active_app is not app or self._in_tick:
                            raise DeviceInputConflict('画面正忙')
                        if app is None:
                            # start() reserves the worker before launching the queue thread.
                            # The refresh below also needs a lease while the worker is idle.
                            self._manual_input_in_progress = idle_input_reserved = True
                        active = self._cut_in_item or self._current_item
                        task_name, run_id = (active.task_name, active.run_id) if active else ('', '')

                    if app is None:
                        try:
                            locks.enter_context(device_lease(identity))
                        except DeviceLeaseBusy as error:
                            raise DeviceInputConflict(str(error)) from error
                    else:
                        runtime = getattr(app, 'runtime', None) or getattr(getattr(app, 'scheduler', None), 'runtime', None)
                        if runtime is None or getattr(app, 'closed', False):
                            raise DeviceInputConflict('画面正忙')

                    with self._lock:
                        self._last_input_at = time.monotonic()
                    if isinstance(gesture, TapInput):
                        message = f'手动点击 {gesture.point}'
                        fields = {'type': 'tap', 'point': gesture.point}
                    else:
                        message = f'手动滑动 {gesture.points[0]} → {gesture.points[-1]}（{gesture.duration_ms} 毫秒）'
                        fields = {'type': 'swipe', 'points': gesture.points, 'duration_ms': gesture.duration_ms}
                    self._log_store.append(device.id, logger_name='yys.console', event='device.input',
                                           task=task_name, run_id=run_id, message=message, fields=fields)

                    if app is None:
                        self._idle_input_fn(device, self._workspace_dir, gesture)
                    else:
                        try:
                            if isinstance(gesture, TapInput):
                                sent = runtime.click(gesture.point, pre_delay=0, post_delay=0)
                            else:
                                sent = runtime.swipe(gesture.points, gesture.duration_ms, pre_delay=0, post_delay=0,
                                                     interpolation=linear())
                        except (RuntimeError, OSError) as error:
                            raise RuntimeError(f'手动操作失败：{error}') from error
                        if sent is False:
                            raise RuntimeError('手动操作失败，设备未确认输入')

                time.sleep(0.3)
                try:
                    capture = self.capture_screenshot(defer_encode=True)
                except (ValueError, RuntimeError, TypeError, OSError) as error:
                    capture = {'captured': False, 'skipped': True, 'reason': 'capture_failed',
                               'message': str(error), 'captured_at': ''}
                return {'ok': True, **capture}
            finally:
                if idle_input_reserved:
                    with self._condition:
                        self._manual_input_in_progress = False
                        self._condition.notify_all()

    def capture_screenshot(self, *, use_task_frame: bool = False, defer_encode: bool = False) -> dict[str, Any]:
        """Capture a frame for the console, optionally leaving encoding to its first reader."""
        with self._screenshot_lock:
            with self._lock:
                app = self._active_app
                device = self._device
                reuse = use_task_frame and app is not None and self._state != 'paused'
                frame = self._task_frame
                cached = self._last_screenshot
            if reuse:
                if frame is None:
                    return {'captured': False, 'skipped': True, 'reason': 'task_frame_pending', 'captured_at': now_iso()}
                image, observed_at = frame
                captured_at = observed_at.isoformat(timespec='microseconds')
                if cached is not None and cached.captured_at == captured_at:
                    screenshot = cached
                else:
                    screenshot = _CapturedScreenshot(captured_at, copy(image) if defer_encode else image)
            elif app is not None:
                if not self._tick_lock.acquire(timeout=0.05):
                    return {'captured': False, 'skipped': True, 'reason': 'tick_busy', 'captured_at': now_iso()}
                try:
                    with self._lock:
                        if self._in_tick:
                            return {'captured': False, 'skipped': True, 'reason': 'tick_busy', 'captured_at': now_iso()}
                        if self._active_app is not app or getattr(app, 'closed', False):
                            return {'captured': False, 'skipped': True, 'reason': 'worker_idle', 'captured_at': now_iso()}
                        shot_fn = self._raw_screenshot_fn
                    if shot_fn is None:
                        runtime = getattr(app, 'runtime', None) or getattr(getattr(app, 'scheduler', None), 'runtime', None)
                        shot_fn = getattr(runtime, 'screenshot', None)
                    if shot_fn is None:
                        return {'captured': False, 'skipped': True, 'reason': 'no_runtime', 'captured_at': now_iso()}
                    image = shot_fn()
                    if defer_encode:
                        image = copy(image)
                    captured_at = now_dt().isoformat(timespec='microseconds')
                finally:
                    self._tick_lock.release()
                screenshot = _CapturedScreenshot(captured_at, image)
            else:
                if self._idle_capture_fn is None:
                    return {'captured': False, 'skipped': True, 'reason': 'worker_idle', 'captured_at': now_iso()}
                try:
                    with self._idle_captures(device) as capture:
                        png = capture()
                except RuntimeError as error:
                    # A held lease means a CLI run or another alias owns the emulator.
                    busy = isinstance(error, DeviceLeaseBusy)
                    return {'captured': False, 'skipped': True, 'reason': 'device_busy' if busy else 'capture_failed',
                            'message': str(error), 'captured_at': now_iso()}
                screenshot = _CapturedScreenshot(now_dt().isoformat(timespec='microseconds'), png=png)
            result: dict[str, Any] = {'captured': True, 'skipped': False, 'captured_at': screenshot.captured_at}
            if not defer_encode:
                result['size'] = len(screenshot.encode(preview=False))
            with self._lock:
                if reuse and self._active_app is not app:
                    return {'captured': False, 'skipped': True, 'reason': 'worker_idle', 'captured_at': now_iso()}
                self._last_screenshot = screenshot
            return result

    def _run_loop(self, resources: QueueResourceCache) -> None:
        final_state = 'idle'
        final_error = ''
        device = self._device
        with log_context(device_id=device.id, store=self._log_store):
            try:
                identity = self._identity_resolver(device)
                device = replace(device, identity=identity)
                with ExitStack() as leases:
                    leases.enter_context(device_lease(identity))
                    connections = QueueConnectionCache()
                    try:
                        while True:
                            with self._lock:
                                if self._stop_requested:
                                    break
                                self._skip_requested = False
                            item = self._pop_next_item(device.id)
                            if item is None:
                                break
                            self._execute_item(device, item, leases, resources, connections)
                            with self._lock:
                                hold_stop = self._manual_hold_requested
                            if item.manual_input_required or hold_stop:
                                break
                    finally:
                        connections.clear()
            except Exception as exc:
                final_state = 'error'
                final_error = str(exc)
                self._log_store.append(device.id, level='ERROR', logger_name=__name__, event='worker.failed',
                                       message=f'工作线程异常: {exc}', fields=exception_log_fields(exc))
            finally:
                with self._lock:
                    self._clear_active_task_locked()
                    self._in_tick = False
                    self._pause_requested = False
                    self._stop_requested = False
                    self._skip_requested = False
                    self._cut_in_skip_requested = False
                    self._manual_hold_requested = False
                    self._state = final_state
                    if final_error:
                        self._last_error = final_error
                self._emit_state()

    def _notify_item(self, device_id: str, item: QueueItem, *, finished: bool = False,
                     progress_in_state: bool = False) -> None:
        with self._lock:
            snapshot = QueueItem.from_dict(item.to_dict())
        if finished:
            self._on_item_finished(device_id, snapshot)
        else:
            self._on_item_updated(device_id, snapshot, progress_in_state)

    def _build_device_app(
        self, device: DeviceConfig, settings: Settings, *, debug_images: str, trace: ConsoleTraceSession,
        resources: QueueResourceCache, connections: QueueConnectionCache,
    ) -> Any:
        if self._app_builder is not None:
            return self._app_builder(device=device, settings=settings, debug_images=debug_images, trace=trace)
        try:
            app, _address, _adb = _build_app(settings, serial=device.serial or None, debug_images=debug_images,
                                            trace=trace, resource_loader=resources, connection_loader=connections)
        except Exception:
            resources.clear()
            raise
        return app

    def _instrument_app(self, app: Any, item: QueueItem, *, trace: ConsoleTraceSession, state_root: Path) -> Any:
        self._raw_screenshot_fn = app.scheduler.runtime.screenshot

        def started_control() -> None:
            bind_device_thread(self._device.id, task_name=item.task_name, store=self._log_store, run_id=item.run_id)
            with self._lock:
                stop = self._stop_requested or self._skip_requested
                pause = self._pause_requested
                self._state = 'stopping' if stop else 'paused' if pause else 'running'
                if pause and not stop:
                    item.status = 'paused'
            if stop:
                app.stop()
            elif pause:
                self._fleet.pause(self._device.id)

        def started() -> None:
            with self._control_lock:
                started_control()
            self._notify_item(self._device.id, item, progress_in_state=True)
            self._emit_state()

        @contextmanager
        def tick_scope(task_name):
            bind_device_thread(self._device.id, task_name=task_name, store=self._log_store, run_id=item.run_id)
            # A pause arriving after scheduler selection must still prevent the next tick.
            with self._condition:
                while self._pause_requested and not (self._stop_requested or self._skip_requested):
                    self._condition.wait(timeout=0.05)
            with self._tick_lock, journal_scope(state_root):
                self._settle_interrupt()
                with self._interrupt_lock:
                    entry = self._interrupt
                    if entry is not None and entry['item'].task_name == task_name:
                        active, reader = entry['item'], entry['handler']
                    else:
                        active, reader = item, self._progress_reader
                with self._lock:
                    allowed = not (self._stop_requested or self._skip_requested or self._manual_hold_requested)
                    self._in_tick = allowed
                    resumed = allowed and active is item and item.status == 'paused' and not self._pause_requested
                    if resumed:
                        item.status = 'running'
                if resumed:
                    self._notify_item(self._device.id, item)
                    self._emit_state()
                try:
                    yield allowed
                finally:
                    preset_step = trace.preset_step(task_name)
                    step = trace.latest_step(task_name) if active.task == 'liudao' else None
                    with self._lock:
                        self._in_tick = False
                        changed = update_progress(active, reader)
                        phase = getattr(reader, 'current_phase', None)
                        phase_changed = phase != self._current_phase
                        self._current_phase = phase
                        preset_step_changed = preset_step != self._current_preset_step
                        self._current_preset_step = preset_step
                        step_changed = step != self._current_step
                        self._current_step = step
                        paused = self._pause_requested and not self._stop_requested
                        if paused:
                            self._state = 'paused'
                            active.status = 'paused'
                    if changed or paused:
                        self._notify_item(self._device.id, active, progress_in_state=changed and not paused)
                    if changed or paused or phase_changed or preset_step_changed or step_changed:
                        self._emit_state()

        def on_boundary(task_name):
            if task_name == item.task_name:
                self._retry_waiting_interrupt(item.run_id)

        def on_frame(image):
            captured_at = now_dt()
            with self._lock:
                if self._active_app is app:
                    # MaaFW supplies an owned snapshot for each capture.
                    self._task_frame = (image, captured_at)

        app.scheduler = ConsoleScheduler.wrap(
            app.scheduler, tick_scope=tick_scope, on_started=started, on_frame=on_frame, on_boundary=on_boundary,
        )
        return app

    def _complete_item(self, item: QueueItem) -> None:
        with self._lock:
            if not self._apply_stop_outcome_locked(item):
                item.status = queue_outcome('done', item.result)
                if item.status == 'done':
                    self._last_error = ''

    def _execute_item(
        self, device: DeviceConfig, item: QueueItem, leases: ExitStack, resources: QueueResourceCache,
        connections: QueueConnectionCache,
    ) -> None:
        with self._lock:
            item.status = 'running'
            item.started_at = item.started_at or now_iso()
            item.error = ''
            self._current_item = item
            self._current_phase = None
            self._current_preset_step = None
            self._current_step = None
        self._notify_item(device.id, item)

        task_name = item.task_name or item.task
        runs_root = self._workspace_dir / '.maaplus/runs'
        trace = ConsoleTraceSession(runs_root, device_id=device.id, log_store=self._log_store, task_name=task_name,
                                    run_id=item.run_id or None)
        with self._lock:
            item.run_id = trace.run_id
        registered_fleet = False
        app: Any = None

        with log_context(device_id=device.id, task_name=task_name, store=self._log_store, run_id=trace.run_id):
            try:
                spec = find_task(item.task)
                task_name = spec.name
                trace.write('task.started', task=task_name)
                with self._lock:
                    if self._stop_requested or self._skip_requested:
                        raise SkipTaskInterrupt()
                config_path = resolve_config_path(device.config_file, self._workspace_dir)
                raw_toml = config_path.read_text(encoding='utf-8-sig')
                settings = validate_toml_text(raw_toml, config_path)
                validate_adb_path(settings.device.adb_path, self._workspace_dir)
                explicit_keys = settings.explicit_keys
                if device.serial and settings.device.serial != device.serial and not device.safe_mode:
                    settings = replace(settings, device=replace(settings.device, serial=device.serial))
                if device.adb_path and settings.device.adb_path != device.adb_path:
                    settings = replace(settings, device=replace(settings.device, adb_path=device.adb_path))
                if settings.explicit_keys != explicit_keys:
                    object.__setattr__(settings, 'explicit_keys', explicit_keys)

                rest_seconds = int(item.options.get('rest_s') or 0)
                if rest_seconds > 0:
                    self._rest(device.id, item, rest_seconds)
                effective_settings, overrides = prepare_task_settings(
                    settings, spec, item.times, device_serial=device.serial, safe_mode=device.safe_mode,
                    options=item.options,
                )
                require_config_approval(config_path, raw_toml, effective_settings, spec.key)
                config = getattr(effective_settings, spec.key)
                run_count = (overrides or {}).get(spec.key, {}).get('times')
                with self._lock:
                    item.run_parameters = record_task_parameters(spec.key, config, run_count)
                debug_images = 'hits' if device.safe_mode else 'on_failure'
                app = self._build_device_app(device, effective_settings, debug_images=debug_images, trace=trace,
                                             resources=resources, connections=connections)
                if device.identity == device.serial:
                    connected_identity = self._identity_resolver(device)
                    if connected_identity != device.identity:
                        leases.enter_context(device_lease(connected_identity))
                        device.identity = connected_identity
                state_root = initialize_device_state(self._workspace_dir, device.identity)
                task_app = self._instrument_app(app, item, trace=trace, state_root=state_root)
                with self._lock:
                    self._active_app = app
                    self._active_config = (config_path, raw_toml, settings)
                with journal_scope(state_root):
                    tasks = register_tasks(task_app, effective_settings, overrides=overrides)
                if device.safe_mode:
                    install_live_observer(app, spec)
                identity = device.identity or device.serial or device.id
                self._fleet.register(device.id, identity, app)
                registered_fleet = True

                def run_managed(interval: int = 0, raise_on_failure: bool = True) -> None:
                    # Start and control requests share this lock. Scheduler initialization
                    # resets pause/stop flags, so the on_started safe point reapplies them.
                    with self._lock:
                        if self._stop_requested or self._skip_requested:
                            raise SkipTaskInterrupt()
                        self._state = 'pausing' if self._pause_requested else 'starting'
                        self._fleet.start(device.id, interval=interval)
                    self._emit_state()
                    self._fleet.wait(device.id)
                    with self._lock:
                        if self._skip_requested or self._stop_requested or self._manual_hold_requested:
                            raise SkipTaskInterrupt()
                    if raise_on_failure:
                        app.raise_for_failures()

                handle, handler = tasks[spec.key]
                if spec.key == 'guild':
                    handler.automatic = bool(item.schedule_id and not item.group_id)
                self._progress_reader = handler
                handle.submit()
                with self._interrupt_lock:
                    self._interrupt_names = set()
                    self._injectable = tasks
                run_managed(interval=effective_settings.device.interval_ms, raise_on_failure=False)
                with self._interrupt_lock:
                    self._injectable = None
                    self._settle_interrupt(final=True)
                    cut_in = set(self._interrupt_names)
                # A cut-in task that failed is reported on its own queue item, not on this one.
                own_failures = tuple(f for f in app.failures if f.task_name not in cut_in)
                if own_failures:
                    raise TaskFailedError(own_failures)
                with self._lock:
                    update_progress(item, handler)
                result_obj = getattr(handler, 'result', None)
                reason = getattr(getattr(handler, 'last_run', None), 'reason', '')
                if result_obj is None and reason:
                    with self._lock:
                        item.result = {'reason': str(reason)}   # e.g. 寮突 already beaten today
                if result_obj is not None and hasattr(result_obj, 'json'):
                    with self._lock:
                        item.result = result_obj.json()
                    from ..handlers.common import Status

                    if getattr(result_obj, 'status', None) is Status.FAILED:
                        raise RuntimeError(getattr(result_obj, 'reason', '') or 'task failed')

                self._complete_item(item)
            except SkipTaskInterrupt:
                with self._lock:
                    if self._skip_requested:
                        item.status, item.error = 'skipped', 'skipped by user'
                    elif self._manual_hold_requested:
                        item.status, item.error = 'cancelled', '插队任务需要手动处理，已暂停队列'
                    else:
                        item.status, item.error = 'cancelled', 'stopped by user'
            except Exception as exc:
                connections.clear()
                with self._lock:
                    if not self._apply_stop_outcome_locked(item):
                        cause = exc
                        if (isinstance(exc, TaskFailedError) and len(exc.failures) == 1
                                and exc.failures[0].task_name == task_name):
                            cause = exc.failures[0].error
                        item.status = 'failed'
                        item.error = friendly_error(str(cause) or type(cause).__name__)
                        self._last_error = item.error
                if item.status == 'failed':
                    report = trace.reports.for_exception(trace, task_name, exc)
                    with self._lock:
                        item.report_path = report
            finally:
                with self._lock:
                    item.finished_at = now_iso()
                try:
                    reason = (item.result or {}).get('reason', '')
                    if item.status == 'pending' and item.manual_input_required:
                        trace.write('logic.step', task=task_name, message=f'{reason}。任务保留在队列。')
                    else:
                        if item.status in ('skipped', 'cancelled') and item.error:
                            reason = item.error
                        trace.write(f'task.{item.status}', task=task_name, completed=item.completed,
                                    target=item.progress_target, status=item.status, error=item.error,
                                    report_path=item.report_path, reason=reason)
                        if item.status == 'skipped':
                            with self._lock:
                                item.report_path = trace.reports.skipped_paths.get(task_name, '')
                except Exception:
                    pass
                with self._interrupt_lock:
                    self._injectable = None
                    self._active_config = None
                    self._waiting_interrupts.clear()
                    self._settle_interrupt(final=True)
                with self._tick_lock:
                    with self._lock:
                        self._clear_active_task_locked()
                    if registered_fleet:
                        try:
                            self._fleet.remove(device.id, wait=True)
                        except Exception:
                            resources.clear()
                            connections.clear()
                    if app is not None and not registered_fleet:
                        try:
                            app.close()
                        except Exception:
                            resources.clear()
                            connections.clear()
                try:
                    trace.close()
                except Exception:
                    pass
                unbind_device_threads(device.id)
                self._notify_item(device.id, item, finished=True)
