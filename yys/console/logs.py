"""Thread-safe log capture, bounded ring buffers, trace forwarding, and WS broadcast."""
from __future__ import annotations

import asyncio
from collections import deque
from contextlib import contextmanager
from datetime import datetime
import logging
from pathlib import Path
import queue
import threading
from typing import Any
import uuid

from ..logic import FailureReports
from ..narration import TaskTraceSession, diagnostic_record


_LOG_CONTEXT = threading.local()
_THREAD_ROUTES_LOCK = threading.Lock()
_THREAD_ROUTES: dict[int, tuple[str, str, 'DeviceLogStore', str]] = {}
_LOGGER_NAMES = ('maaplus', 'yys')


def _safe_json_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _safe_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_safe_json_value(v) for v in value]
    return str(value)


def filter_log_entries(entries: list[dict[str, Any]], *, after_seq: int = 0, limit: int = 500, level: str = '',
                       task: str = '', search: str = '', run_id: str = '') -> list[dict[str, Any]]:
    levels = {value for part in level.split(',') if (value := part.strip().upper())}
    task_filter = task.strip()
    needle = search.strip().lower()
    run_filter = run_id.strip()
    filtered: list[dict[str, Any]] = []
    for entry in entries:
        if entry['seq'] <= after_seq:
            continue
        if levels and entry['level'] not in levels:
            continue
        if task_filter and entry['task'] != task_filter:
            continue
        if run_filter and entry.get('run_id') != run_filter:
            continue
        if needle:
            haystack = f"{entry['message']} {entry['logger']} {entry['task']} {entry['event']}".lower()
            if needle not in haystack:
                continue
        filtered.append(entry)
    if limit > 0 and len(filtered) > limit:
        return filtered[-limit:]
    return filtered


def format_log_text(entries: list[dict[str, Any]]) -> str:
    lines = []
    for entry in entries:
        task_tag = f"[{entry['task']}] " if entry['task'] else ''
        lines.append(f"{entry['ts']} {entry['level']:<7} {entry['logger']} {task_tag}{entry['message']}")
    return '\n'.join(lines) + ('\n' if lines else '')


class EventBroadcaster:
    """Non-blocking asyncio queue broadcaster safe to call from synchronous worker threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._clients: dict[str, tuple[asyncio.Queue[dict[str, Any]], str | None, bool]] = {}
        self._pending: deque[tuple[dict[str, Any], bool]] = deque(maxlen=2000)
        self._scheduled = False
        self._overflowed = False

    def attach_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        with self._lock:
            self._loop = loop
            if loop is None:
                self._pending.clear()
                self._scheduled = False

    def subscribe(self, *, device_id: str | None = None, maxsize: int = 2000,
                  compact_progress: bool = False) -> tuple[str, asyncio.Queue[dict[str, Any]]]:
        client_id = uuid.uuid4().hex
        client_queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=max(2, maxsize))
        with self._lock:
            self._clients[client_id] = (client_queue, device_id, compact_progress)
        return client_id, client_queue

    def unsubscribe(self, client_id: str) -> None:
        with self._lock:
            self._clients.pop(client_id, None)

    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def needs_full_progress(self, device_id: str) -> bool:
        with self._lock:
            return any(not compact and device in (None, device_id) for _, device, compact in self._clients.values())

    @staticmethod
    def _push_nonblocking(target: asyncio.Queue[dict[str, Any]], event: dict[str, Any]) -> None:
        try:
            target.put_nowait(event)
        except asyncio.QueueFull:
            while not target.empty():
                target.get_nowait()
            target.put_nowait({'type': 'resync_required'})
            try:
                target.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def publish(self, event: dict[str, Any], *, legacy_progress_only: bool = False) -> None:
        with self._lock:
            loop = self._loop
            if not self._clients or loop is None or loop.is_closed():
                return
            if len(self._pending) == self._pending.maxlen:
                self._overflowed = True
            self._pending.append((event, legacy_progress_only))
            if self._scheduled:
                return
            self._scheduled = True
            try:
                loop.call_soon_threadsafe(self._drain)
            except RuntimeError:
                self._scheduled = False

    def _drain(self) -> None:
        with self._lock:
            pending = list(self._pending)
            self._pending.clear()
            clients = list(self._clients.values())
            overflowed = self._overflowed
            self._overflowed = False
            self._scheduled = False
        for event, legacy_progress_only in pending:
            for target, device, compact in clients:
                if compact and legacy_progress_only:
                    continue
                if device is None or event.get('device_id') in (None, device):
                    self._push_nonblocking(target, event)
        if overflowed:
            for target, _device, _compact in clients:
                self._push_nonblocking(target, {'type': 'resync_required'})


class DeviceLogStore:
    """Bounded per-device log & trace ring buffer for real-time streaming and late joiners."""

    def __init__(self, broadcaster: EventBroadcaster, *, max_entries: int = 20000) -> None:
        self._lock = threading.Lock()
        self._broadcaster = broadcaster
        self._max_entries = max_entries
        self._buffers: dict[str, deque[dict[str, Any]]] = {}
        self._seq = 0

    def append(
        self,
        device_id: str,
        *,
        level: str = 'INFO',
        logger_name: str = 'yys',
        task: str = '',
        message: str = '',
        kind: str = 'log',
        event: str = '',
        fields: dict[str, Any] | None = None,
        ts: str | None = None,
        run_id: str = '',
    ) -> dict[str, Any]:
        timestamp = ts or datetime.now().astimezone().isoformat(timespec='milliseconds')
        with self._lock:
            self._seq += 1
            entry = {
                'seq': self._seq,
                'ts': timestamp,
                'device_id': device_id,
                'level': str(level or 'INFO').upper(),
                'logger': logger_name,
                'task': task or '',
                'message': message,
                'kind': kind,
                'event': event,
                'fields': _safe_json_value(fields) if fields else {},
            }
            if run_id:
                entry['run_id'] = run_id
            buf = self._buffers.get(device_id)
            if buf is None:
                buf = deque(maxlen=self._max_entries)
                self._buffers[device_id] = buf
            buf.append(entry)
            self._broadcaster.publish({'type': 'log', 'device_id': device_id, 'entry': entry})
        return entry

    def query(
        self,
        device_id: str,
        *,
        after_seq: int = 0,
        limit: int = 500,
        level: str = '',
        task: str = '',
        search: str = '',
        run_id: str = '',
    ) -> list[dict[str, Any]]:
        with self._lock:
            buf = list(self._buffers.get(device_id, ()))
        return filter_log_entries(buf, after_seq=after_seq, limit=limit, level=level,
                                  task=task, search=search, run_id=run_id)

    def export_text(self, device_id: str, **filters: Any) -> str:
        return format_log_text(self.query(device_id, limit=0, **filters))

    def clear(self, device_id: str) -> None:
        with self._lock:
            buf = self._buffers.get(device_id)
            if buf is not None:
                buf.clear()
            # Serialize this replacement with append events for every subscribed console.
            self._broadcaster.publish({'type': 'log_backlog', 'device_id': device_id,
                                       'entries': [], 'replace': True})


@contextmanager
def log_context(
    *,
    device_id: str | None = None,
    task_name: str | None = None,
    store: DeviceLogStore | None = None,
    run_id: str | None = None,
):
    prev_device = getattr(_LOG_CONTEXT, 'device_id', None)
    prev_task = getattr(_LOG_CONTEXT, 'task_name', None)
    prev_store = getattr(_LOG_CONTEXT, 'store', None)
    prev_run = getattr(_LOG_CONTEXT, 'run_id', None)
    if device_id is not None:
        _LOG_CONTEXT.device_id = device_id
    if task_name is not None:
        _LOG_CONTEXT.task_name = task_name
    if store is not None:
        _LOG_CONTEXT.store = store
    if run_id is not None or (device_id is not None and device_id != prev_device):
        _LOG_CONTEXT.run_id = run_id
    try:
        yield
    finally:
        _LOG_CONTEXT.device_id = prev_device
        _LOG_CONTEXT.task_name = prev_task
        _LOG_CONTEXT.store = prev_store
        _LOG_CONTEXT.run_id = prev_run


def bind_device_thread(
    device_id: str,
    *,
    task_name: str,
    store: DeviceLogStore,
    thread_id: int | None = None,
    run_id: str = '',
) -> None:
    tid = threading.get_ident() if thread_id is None else thread_id
    with _THREAD_ROUTES_LOCK:
        _THREAD_ROUTES[tid] = (device_id, task_name, store, run_id)


def unbind_device_threads(device_id: str) -> None:
    with _THREAD_ROUTES_LOCK:
        stale = [tid for tid, route in _THREAD_ROUTES.items() if route[0] == device_id]
        for tid in stale:
            del _THREAD_ROUTES[tid]


class _ThreadContextLogHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        device_id = getattr(record, 'device_id', None) or getattr(_LOG_CONTEXT, 'device_id', None)
        task_name = getattr(record, 'task_name', None) or getattr(_LOG_CONTEXT, 'task_name', '') or ''
        run_id = getattr(record, 'run_id', None) or getattr(_LOG_CONTEXT, 'run_id', '') or ''
        store = getattr(_LOG_CONTEXT, 'store', None)
        if not device_id or store is None:
            with _THREAD_ROUTES_LOCK:
                route = _THREAD_ROUTES.get(threading.get_ident())
            if route is not None:
                device_id, routed_task, store, routed_run = route
                task_name = task_name or routed_task
                run_id = run_id or routed_run
        if not device_id or store is None:
            return
        try:
            if not diagnostic_record(record):
                return
            message = record.getMessage()
            fields = {}
            if record.exc_info and record.exc_info[1] is not None:
                error = record.exc_info[1]
                cause = f'{type(error).__name__}: {error}'
                if cause not in message:
                    message += f' · {cause}'
                fields['traceback'] = record.exc_text or logging.Formatter().formatException(record.exc_info)
            store.append(
                device_id,
                level=record.levelname,
                logger_name=record.name,
                task=task_name,
                message=message,
                kind='log',
                fields=fields,
                run_id=run_id,
            )
        except Exception:
            pass


_HANDLER_LOCK = threading.Lock()
_INSTALLED_HANDLER: _ThreadContextLogHandler | None = None


def ensure_log_capture_installed() -> _ThreadContextLogHandler:
    """Attach the thread-context router once to `maaplus` and `yys` loggers."""
    global _INSTALLED_HANDLER
    with _HANDLER_LOCK:
        if _INSTALLED_HANDLER is None:
            _INSTALLED_HANDLER = _ThreadContextLogHandler(level=logging.WARNING)
        for name in _LOGGER_NAMES:
            target = logging.getLogger(name)
            if _INSTALLED_HANDLER not in target.handlers:
                target.addHandler(_INSTALLED_HANDLER)
        return _INSTALLED_HANDLER


class ConsoleTraceSession(TaskTraceSession):
    """Forward the same entries written to disk to the device's live log."""

    def __init__(
        self,
        root: Path,
        *,
        device_id: str,
        log_store: DeviceLogStore,
        task_name: str = '',
        run_id: str | None = None,
    ) -> None:
        self._device_id = device_id
        self._log_store = log_store
        self.reports = FailureReports(self._step)
        super().__init__(root, emit=self.reports, task_name=task_name, run_id=run_id)

    def _step(self, *, level: str, task: str, message: str, event: str, fields: dict[str, Any]) -> None:
        self._log_store.append(
            self._device_id, level=level, logger_name='yys.step', task=task,
            message=message, kind='step', event=event, fields=fields, run_id=self.run_id,
        )
