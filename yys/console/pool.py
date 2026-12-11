"""Multi-device worker pool and screenshot/app utility helpers."""
from __future__ import annotations

import io
from pathlib import Path
import threading
from typing import Any, Callable

from maaplus import InstanceManager
from PIL import Image

from .logs import DeviceLogStore, EventBroadcaster
from .device_input import DeviceInputConflict, IdleInputFn
from .models import DeviceConfig, QueueItem
from .squad import SquadCoordinator


class SkipTaskInterrupt(BaseException):
    """Internal control signal used when skipping the active task."""


def _screenshot_image(image: Any) -> Image.Image:
    ndim = getattr(image, 'ndim', 0)
    if ndim == 3 and image.shape[2] == 3:
        rgb = image[:, :, ::-1]
    elif ndim == 3 and image.shape[2] == 4:
        rgb = image[:, :, [2, 1, 0, 3]]
    else:
        rgb = image
    return Image.fromarray(rgb)


def encode_screenshot_png(image: Any) -> bytes:
    """Convert MaaFW/Runtime ndarray or raw PNG bytes into PNG bytes."""
    if isinstance(image, (bytes, bytearray)):
        return bytes(image)
    buffer = io.BytesIO()
    _screenshot_image(image).save(buffer, format='PNG')
    return buffer.getvalue()


def encode_screenshot_preview(image: Any) -> bytes:
    """Produce a bounded JPEG for the inline phone preview."""
    if isinstance(image, (bytes, bytearray)):
        with Image.open(io.BytesIO(image)) as source:
            frame = source.convert('RGB')
    else:
        frame = _screenshot_image(image)
        if frame.mode != 'RGB':
            frame = frame.convert('RGB')
    frame.thumbnail((720, 720), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    frame.save(buffer, format='JPEG', quality=84, subsampling=0)
    return buffer.getvalue()


class WorkerPool:
    """Coordinates one DeviceWorker per configured device using one shared InstanceManager."""

    def __init__(
        self,
        *,
        workspace_dir: Path,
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
        self._workspace_dir = workspace_dir
        self._log_store = log_store
        self._broadcaster = broadcaster
        self._pop_next_item = pop_next_item
        self._pending_delay = pending_delay
        self._clock = clock
        self._runtime_limits = runtime_limits
        self._on_item_updated = on_item_updated
        self._on_item_finished = on_item_finished
        self._app_builder = app_builder
        self._idle_capture_fn = idle_capture_fn
        self._idle_input_fn = idle_input_fn
        self._identity_resolver = identity_resolver
        from ..emulator_power import EmulatorPower
        self.power = EmulatorPower(workspace_dir)
        self.squads = SquadCoordinator()
        self._fleet = InstanceManager()
        self._lock = threading.Lock()
        self._workers: dict[str, Any] = {}

    def sync_devices(self, devices: list[DeviceConfig]) -> None:
        from .worker import DeviceWorker

        retired = []
        with self._lock:
            target_ids = {device.id for device in devices}
            created = {}
            for device in devices:
                if device.id not in self._workers:
                    created[device.id] = DeviceWorker(
                        device,
                        workspace_dir=self._workspace_dir,
                        fleet=self._fleet,
                        log_store=self._log_store,
                        broadcaster=self._broadcaster,
                        pop_next_item=self._pop_next_item,
                        pending_delay=self._pending_delay,
                        clock=self._clock,
                        runtime_limits=self._runtime_limits,
                        on_item_updated=self._on_item_updated,
                        on_item_finished=self._on_item_finished,
                        app_builder=self._app_builder,
                        idle_capture_fn=self._idle_capture_fn,
                        idle_input_fn=self._idle_input_fn,
                        identity_resolver=self._identity_resolver,
                    )
                    created[device.id].emulator_power = self.power
                    created[device.id].squads = self.squads
            for device in devices:
                if existing := self._workers.get(device.id):
                    existing.update_device(device)
            self._workers.update(created)
            for obsolete in list(self._workers):
                if obsolete not in target_ids:
                    worker = self._workers[obsolete]
                    if worker.status_snapshot()['state'] in ('idle', 'error'):
                        retired.append(self._workers.pop(obsolete))
        for worker in retired:
            worker.close()

    def get(self, device_id: str) -> Any:
        with self._lock:
            worker = self._workers.get(device_id)
        if worker is None:
            raise KeyError(f'Unknown device: {device_id}')
        return worker

    def all_snapshots(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            workers = list(self._workers.items())
        return {dev_id: worker.status_snapshot() for dev_id, worker in workers}

    def orphan_workers(self) -> list[str]:
        with self._lock:
            workers = tuple(self._workers.items())
        active = {'starting', 'running', 'pausing', 'paused', 'stopping'}
        missing = []
        for device_id, worker in workers:
            state = worker.status_snapshot()['state']
            thread = getattr(worker, '_thread', None)
            if state in active and (thread is None or not thread.is_alive()):
                missing.append(device_id)
        return sorted(missing)

    def start_all(self, devices: list[DeviceConfig], has_pending: Callable[[str], bool]) -> list[str]:
        started: list[str] = []
        for device in devices:
            if not device.enabled or not has_pending(device.id):
                continue
            worker = self.get(device.id)
            try:
                started_now = worker.start()
            except DeviceInputConflict as error:
                self._log_store.append(device.id, level='WARNING', logger_name='yys.console', message=str(error))
                continue
            if started_now:
                started.append(device.id)
        return started

    def pause_all(self) -> None:
        with self._lock:
            workers = list(self._workers.values())
        for worker in workers:
            worker.pause()

    def resume_all(self) -> None:
        with self._lock:
            workers = list(self._workers.values())
        for worker in workers:
            worker.resume()

    def stop_all(self, *, wait: bool = True, timeout: float | None = 10.0) -> None:
        with self._lock:
            workers = list(self._workers.values())
        for worker in workers:
            worker.stop(wait=False)
        if wait:
            for worker in workers:
                worker.join(timeout=timeout)

    def close(self) -> None:
        self.power.close()
        with self._lock:
            workers = list(self._workers.values())
        for worker in workers:
            worker.close()
        for worker in workers:
            worker.join()
        self._fleet.close(wait=True)
