"""Serialize start, pause, stop and task cancellation."""
from __future__ import annotations

from ..device_input import DeviceInputConflict
from ..models import DeviceConfig, QueueItem
from typing import Any
import threading
from .common import serialized_control
from .. import worker as worker_bindings


class WorkerControls:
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
                'game_maintenance': dict(self._game_wait) if self._game_wait else None,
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

    def request_soft_drain(self, occurrence_id):
        with self._lock:
            self._drain_target = occurrence_id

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
                self._resource_cache = worker_bindings.QueueResourceCache()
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
                if self._state in ('idle', 'error', 'stopping', 'maintenance_wait'):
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
            if self.runtime_limits:
                self.runtime_limits.stop(self._device.id)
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
                    if self.runtime_limits:
                        self.runtime_limits.start(self._device, active.account_id)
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
