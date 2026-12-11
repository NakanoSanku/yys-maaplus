"""Cached screen capture, calibration and manual input."""
from __future__ import annotations

from ...bootstrap import DeviceLeaseBusy, device_lease
from ...diagnostics import check_manual_resume
from ..device_input import DeviceInput, DeviceInputConflict, DeviceInputRateLimited, TapInput
from ..discovery import adb_idle_capture
from ..models import DeviceConfig, now_dt, now_iso
from contextlib import ExitStack, contextmanager
from copy import copy
from functools import partial
from maaplus.path import linear
from typing import Any
from .common import _CapturedScreenshot
from .. import worker as worker_bindings


class WorkerScreen:
    @contextmanager
    def _idle_captures(self, device: DeviceConfig):
        with device_lease(self._identity_resolver(device)):
            yield partial(self._idle_capture_fn or adb_idle_capture, device, self._workspace_dir)

    def calibrate_courtyard(self, account_id=''):
        from ...persistence import Journal, device_state_root
        from ...ui.skin_calibration import calibrate
        with self._screenshot_lock:
            with self._lock:
                self._require_idle_input_finished_locked()
                if self._closed or self._state not in ('idle', 'error'):
                    raise RuntimeError('校准前请先停止任务')
                device = self._device
                if self._resource_cache is None:
                    self._resource_cache = worker_bindings.QueueResourceCache()
                resources = self._resource_cache
            identity = self._identity_resolver(device)
            with self._idle_captures(device) as capture:
                root = device_state_root(self._workspace_dir, identity)
                if device.accounts:
                    account = account_id or Journal('active_account', root).read().get('id')
                    if not account and len(device.accounts) == 1:
                        account = next(iter(device.accounts))
                    if account not in device.accounts:
                        raise ValueError('请先选择已配置的庭院校准账号')
                    root = device_state_root(self._workspace_dir, identity, account)
                elif account_id:
                    raise ValueError('此设备尚未配置目标账号')
                return calibrate(capture, root, resource_loader=resources)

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
                    self._resource_cache = worker_bindings.QueueResourceCache()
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

    @contextmanager
    def reserve_idle_device(self):
        """Exclude worker starts and local input while an external controller holds the ADB lease."""
        if not self._screenshot_lock.acquire(blocking=False):
            raise DeviceInputConflict('画面正忙，请稍后再试')
        try:
            with self._condition:
                self._require_idle_input_finished_locked()
                if self._closed or self._state not in ('idle', 'error') or self._active_app is not None:
                    raise DeviceInputConflict('请等待设备结束任务后再运行只读巡游')
                self._manual_input_in_progress = True
            try:
                yield
            finally:
                with self._condition:
                    self._manual_input_in_progress = False
                    self._condition.notify_all()
        finally:
            self._screenshot_lock.release()

    def send_input(self, gesture: DeviceInput, *, expected_frame=None, on_attempt=None) -> dict[str, Any]:
        # Measure arrivals before a previous input's screenshot delay can space them out.
        requested_at = worker_bindings.time.monotonic()
        with self._screenshot_lock:
            with self._lock:
                self._require_manual_input_state_locked()
                if expected_frame is not None and (self._last_screenshot is None
                                                   or self._last_screenshot.captured_at != expected_frame):
                    raise DeviceInputConflict('画面已刷新，请重新标点并确认后再实机点击')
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
                        self._last_input_at = worker_bindings.time.monotonic()
                    if isinstance(gesture, TapInput):
                        message = f'手动点击 {gesture.point}'
                        fields = {'type': 'tap', 'point': gesture.point}
                    else:
                        message = f'手动滑动 {gesture.points[0]} → {gesture.points[-1]}（{gesture.duration_ms} 毫秒）'
                        fields = {'type': 'swipe', 'points': gesture.points, 'duration_ms': gesture.duration_ms}
                    self._log_store.append(device.id, logger_name='yys.console', event='device.input',
                                           task=task_name, run_id=run_id, message=message, fields=fields)

                    if on_attempt is not None:
                        on_attempt()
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

                worker_bindings.time.sleep(0.3)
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
