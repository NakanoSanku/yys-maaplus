"""Multi-device worker pool and screenshot/app utility helpers."""
from __future__ import annotations

import io
from pathlib import Path
import threading
from typing import Any, Callable

from maaplus import InstanceManager
from PIL import Image

from .logs import DeviceLogStore, EventBroadcaster
from .models import DeviceConfig, QueueItem


class SkipTaskInterrupt(BaseException):
    """Internal control signal used when skipping the active task."""


def encode_screenshot_png(image: Any) -> bytes:
    """Convert MaaFW/Runtime ndarray or raw PNG bytes into PNG bytes."""
    if isinstance(image, (bytes, bytearray)):
        return bytes(image)
    ndim = getattr(image, 'ndim', 0)
    if ndim == 3 and image.shape[2] == 3:
        rgb = image[:, :, ::-1]
    elif ndim == 3 and image.shape[2] == 4:
        rgb = image[:, :, [2, 1, 0, 3]]
    else:
        rgb = image
    buffer = io.BytesIO()
    Image.fromarray(rgb).save(buffer, format='PNG')
    return buffer.getvalue()


class ManagedAppProxy:
    """Routes DailyQueue/ScrollQueue `.run()` calls through InstanceManager."""

    def __init__(self, real_app: Any, run_step_fn: Callable[[int, bool], None]) -> None:
        self._real = real_app
        self._run_step_fn = run_step_fn

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def run(self, *, interval: int = 0, raise_on_failure: bool = True) -> None:
        self._run_step_fn(interval, raise_on_failure)


class QueueProgressReader:
    def __init__(self, item: QueueItem) -> None:
        self._item = item

    @property
    def completed(self) -> int:
        return self._item.completed


def extract_report_path(app: Any) -> str:
    if app is None or not hasattr(app, 'failures'):
        return ''
    try:
        failures = app.failures()
    except Exception:
        return ''
    for failure in reversed(list(failures or ())):
        summary = getattr(failure, 'summary', None) or failure
        report_path = getattr(summary, 'report_path', None)
        if report_path:
            return str(report_path)
    return ''


class WorkerPool:
    """Coordinates one DeviceWorker per configured device using one shared InstanceManager."""

    def __init__(
        self,
        *,
        workspace_dir: Path,
        log_store: DeviceLogStore,
        broadcaster: EventBroadcaster,
        pop_next_item: Callable[[str], QueueItem | None],
        on_item_updated: Callable[[str, QueueItem], None],
        on_item_finished: Callable[[str, QueueItem], None],
        app_builder: Callable[..., Any] | None = None,
        idle_capture_fn: Callable[[DeviceConfig, Path], bytes] | None = None,
        identity_resolver: Callable[[DeviceConfig], str] | None = None,
    ) -> None:
        self._workspace_dir = workspace_dir
        self._log_store = log_store
        self._broadcaster = broadcaster
        self._pop_next_item = pop_next_item
        self._on_item_updated = on_item_updated
        self._on_item_finished = on_item_finished
        self._app_builder = app_builder
        self._idle_capture_fn = idle_capture_fn
        self._identity_resolver = identity_resolver
        self._fleet = InstanceManager()
        self._lock = threading.Lock()
        self._workers: dict[str, Any] = {}

    def sync_devices(self, devices: list[DeviceConfig]) -> None:
        from .worker import DeviceWorker

        with self._lock:
            target_ids = {device.id for device in devices}
            for device in devices:
                existing = self._workers.get(device.id)
                if existing is not None:
                    existing.update_device(device)
                else:
                    self._workers[device.id] = DeviceWorker(
                        device,
                        workspace_dir=self._workspace_dir,
                        fleet=self._fleet,
                        log_store=self._log_store,
                        broadcaster=self._broadcaster,
                        pop_next_item=self._pop_next_item,
                        on_item_updated=self._on_item_updated,
                        on_item_finished=self._on_item_finished,
                        app_builder=self._app_builder,
                        idle_capture_fn=self._idle_capture_fn,
                        identity_resolver=self._identity_resolver,
                    )
            for obsolete in list(self._workers):
                if obsolete not in target_ids:
                    worker = self._workers[obsolete]
                    if worker.status_snapshot()['state'] == 'idle':
                        del self._workers[obsolete]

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

    def start_all(self, devices: list[DeviceConfig], has_pending: Callable[[str], bool]) -> list[str]:
        started: list[str] = []
        for device in devices:
            if not device.enabled or not has_pending(device.id):
                continue
            worker = self.get(device.id)
            if worker.start():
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
        with self._lock:
            workers = list(self._workers.values())
        for worker in workers:
            worker.close()
        for worker in workers:
            worker.join()
        self._fleet.close(wait=True)
