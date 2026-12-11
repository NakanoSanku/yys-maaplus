"""Dedicated per-device worker built on MaaPlus InstanceManager."""

from __future__ import annotations

import threading
import time as time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from maaplus import InstanceManager
from ..bootstrap import (
    _build_app as _build_app,
    QueueResourceCache, resolve_device_identity,
)
from ..diagnostics import install_live_observer as install_live_observer
from ..settings import Settings
from ..tasks import register_tasks as register_tasks
from .device_input import IdleInputFn
from .discovery import adb_idle_input
from .logs import (
    DeviceLogStore,
    EventBroadcaster,
)
from .models import DeviceConfig, QueueItem
from .pool import (
    encode_screenshot_png as encode_screenshot_png,
    encode_screenshot_preview as encode_screenshot_preview,
)

from .workers.interrupts import WorkerInterrupts
from .workers.controls import WorkerControls
from .workers.screen import WorkerScreen
from .workers.run_loop import WorkerRunLoop
from .workers.execution import WorkerExecution
from .workers.common import (
    _CapturedScreenshot,
    ConsoleScheduler as ConsoleScheduler,
    checkpoint_round as checkpoint_round,
    serialized_config as serialized_config,
    serialized_control as serialized_control,
    serialized_lifecycle as serialized_lifecycle,
    update_progress as update_progress,
)



class DeviceWorker(WorkerInterrupts, WorkerControls, WorkerScreen, WorkerRunLoop, WorkerExecution):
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
        pending_delay: Callable[[str], float | None] | None = None,
        clock=None,
        runtime_limits=None,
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
        self._pending_delay = pending_delay
        self._clock = clock or (lambda: datetime.now().astimezone())
        self._game_wait = None
        self.runtime_limits = runtime_limits
        self._runtime_hold_until = 0
        self._cut_in_maintenance = None
        self._drain_target = None
        self._drained_for = ''
        self._on_item_updated = on_item_updated
        self._on_item_finished = on_item_finished
        self._app_builder = app_builder
        self._idle_capture_fn = idle_capture_fn
        self._idle_input_fn = idle_input_fn or adb_idle_input
        self._identity_resolver = identity_resolver or (lambda dev: resolve_device_identity(dev.serial, dev.adb_path))
        self.emulator_power = None
        self._start_mute_queued = False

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
