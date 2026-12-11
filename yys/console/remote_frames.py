"""Shared, per-device screenshot refresh for the read-only Bot and MCP tools."""

from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from time import monotonic


FRESH_SECONDS = 5
THROTTLE_SECONDS = 3


def _age_seconds(captured_at):
    try:
        captured = datetime.fromisoformat(captured_at).astimezone()
    except (TypeError, ValueError):
        return None
    return max(0.0, (datetime.now(captured.tzinfo) - captured).total_seconds())


@dataclass
class _Refresh:
    lock: object = field(default_factory=Lock)
    attempted_at: float = -float('inf')


class RemoteFrames:
    def __init__(self, service):
        self.service = service
        self._lock = Lock()
        self._devices = {}

    def _current(self, device_id):
        png, captured_at = self.service.get_screenshot_png(device_id)
        return png, captured_at, _age_seconds(captured_at) if png else None

    def get(self, device_id, *, fresh=True):
        snapshot = self._current(device_id)
        if not fresh or snapshot[2] is not None and snapshot[2] <= FRESH_SECONDS:
            return snapshot
        with self._lock:
            refresh = self._devices.setdefault(device_id, _Refresh())
        with refresh.lock:
            png, captured_at, age = self._current(device_id)
            if (age is not None and age <= FRESH_SECONDS) or monotonic() - refresh.attempted_at < THROTTLE_SECONDS:
                return png, captured_at, age
            retry_next_frame = False
            try:
                capture = self.service.capture_screenshot(device_id, use_task_frame=True)
                retry_next_frame = bool(capture and capture.get('reason') in ('task_frame_pending', 'tick_busy'))
            except (OSError, RuntimeError, ValueError):
                if not png:
                    raise
            finally:
                if not retry_next_frame:
                    refresh.attempted_at = monotonic()
            return self._current(device_id)
