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

from maaplus.dev import TraceSession

from .narration import StepNarrator, decision_name


_LOG_CONTEXT = threading.local()
_THREAD_ROUTES_LOCK = threading.Lock()
_THREAD_ROUTES: dict[int, tuple[str, str, 'DeviceLogStore']] = {}
_LOGGER_NAMES = ('maaplus', 'yys')
# English bookkeeping from the framework; the step log says the same thing in plain words.
_NARRATED_PREFIXES = ('task requested', 'task started', 'task completed', 'task tick failed',
                      'task failed', 'failure report task=', 'scheduler started', 'scheduler stopped',
                      'scheduler stop requested', 'task trigger due')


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


class EventBroadcaster:
    """Non-blocking asyncio queue broadcaster safe to call from synchronous worker threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._clients: dict[str, tuple[asyncio.Queue[dict[str, Any]], str | None]] = {}
        self._pending: deque[dict[str, Any]] = deque(maxlen=2000)
        self._scheduled = False
        self._overflowed = False

    def attach_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        with self._lock:
            self._loop = loop
            if loop is None:
                self._pending.clear()
                self._scheduled = False

    def subscribe(self, *, device_id: str | None = None, maxsize: int = 2000) -> tuple[str, asyncio.Queue[dict[str, Any]]]:
        client_id = uuid.uuid4().hex
        client_queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=max(2, maxsize))
        with self._lock:
            self._clients[client_id] = (client_queue, device_id)
        return client_id, client_queue

    def unsubscribe(self, client_id: str) -> None:
        with self._lock:
            self._clients.pop(client_id, None)

    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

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

    def publish(self, event: dict[str, Any]) -> None:
        with self._lock:
            loop = self._loop
            if not self._clients or loop is None or loop.is_closed():
                return
            if len(self._pending) == self._pending.maxlen:
                self._overflowed = True
            self._pending.append(event)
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
        for event in pending:
            for target, device in clients:
                if device is None or event.get('device_id') in (None, device):
                    self._push_nonblocking(target, event)
        if overflowed:
            for target, _device in clients:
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
    ) -> list[dict[str, Any]]:
        level_upper = level.strip().upper()
        task_filter = task.strip()
        needle = search.strip().lower()
        with self._lock:
            buf = list(self._buffers.get(device_id, ()))
        filtered: list[dict[str, Any]] = []
        for entry in buf:
            if entry['seq'] <= after_seq:
                continue
            if level_upper and entry['level'] != level_upper:
                continue
            if task_filter and entry['task'] != task_filter:
                continue
            if needle:
                haystack = f"{entry['message']} {entry['logger']} {entry['task']} {entry['event']}".lower()
                if needle not in haystack:
                    continue
            filtered.append(entry)
        if limit > 0 and len(filtered) > limit:
            return filtered[-limit:]
        return filtered

    def export_text(self, device_id: str, **filters: Any) -> str:
        entries = self.query(device_id, limit=0, **filters)
        lines = []
        for entry in entries:
            task_tag = f"[{entry['task']}] " if entry['task'] else ''
            lines.append(f"{entry['ts']} {entry['level']:<7} {entry['logger']} {task_tag}{entry['message']}")
        return '\n'.join(lines) + ('\n' if lines else '')

    def clear(self, device_id: str) -> None:
        with self._lock:
            buf = self._buffers.get(device_id)
            if buf is not None:
                buf.clear()


@contextmanager
def log_context(
    *,
    device_id: str | None = None,
    task_name: str | None = None,
    store: DeviceLogStore | None = None,
):
    prev_device = getattr(_LOG_CONTEXT, 'device_id', None)
    prev_task = getattr(_LOG_CONTEXT, 'task_name', None)
    prev_store = getattr(_LOG_CONTEXT, 'store', None)
    if device_id is not None:
        _LOG_CONTEXT.device_id = device_id
    if task_name is not None:
        _LOG_CONTEXT.task_name = task_name
    if store is not None:
        _LOG_CONTEXT.store = store
    try:
        yield
    finally:
        _LOG_CONTEXT.device_id = prev_device
        _LOG_CONTEXT.task_name = prev_task
        _LOG_CONTEXT.store = prev_store


def bind_device_thread(
    device_id: str,
    *,
    task_name: str,
    store: DeviceLogStore,
    thread_id: int | None = None,
) -> None:
    tid = threading.get_ident() if thread_id is None else thread_id
    with _THREAD_ROUTES_LOCK:
        _THREAD_ROUTES[tid] = (device_id, task_name, store)


def unbind_device_threads(device_id: str) -> None:
    with _THREAD_ROUTES_LOCK:
        stale = [tid for tid, route in _THREAD_ROUTES.items() if route[0] == device_id]
        for tid in stale:
            del _THREAD_ROUTES[tid]


class _ThreadContextLogHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        device_id = getattr(record, 'device_id', None) or getattr(_LOG_CONTEXT, 'device_id', None)
        task_name = getattr(record, 'task_name', None) or getattr(_LOG_CONTEXT, 'task_name', '') or ''
        store = getattr(_LOG_CONTEXT, 'store', None)
        if not device_id or store is None:
            with _THREAD_ROUTES_LOCK:
                route = _THREAD_ROUTES.get(threading.get_ident())
            if route is not None:
                device_id, routed_task, store = route
                task_name = task_name or routed_task
        if not device_id or store is None:
            return
        try:
            if record.name.startswith('maaplus') and str(record.msg).startswith(_NARRATED_PREFIXES):
                return
            if record.name == 'yys.logic':
                return  # the same line arrives through the trace as 【逻辑】
            message = record.getMessage()
            if record.exc_info and not record.exc_text:
                message = f'{message}\n{logging.Formatter().formatException(record.exc_info)}'
            elif record.exc_text:
                message = f'{message}\n{record.exc_text}'
            store.append(
                device_id,
                level=record.levelname,
                logger_name=record.name,
                task=task_name,
                message=message,
                kind='log',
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
            _INSTALLED_HANDLER = _ThreadContextLogHandler(level=logging.INFO)
        for name in _LOGGER_NAMES:
            target = logging.getLogger(name)
            if _INSTALLED_HANDLER not in target.handlers:
                target.addHandler(_INSTALLED_HANDLER)
            if target.level == logging.NOTSET or target.level > logging.INFO:
                target.setLevel(logging.INFO)
        return _INSTALLED_HANDLER


def _format_trace_message(event: str, fields: dict[str, Any]) -> str:
    task_label = str(fields.get('task') or fields.get('name') or '')
    detail = str(fields.get('reason') or fields.get('error') or fields.get('status') or '')
    parts = [event]
    if task_label:
        parts.append(f'task={task_label}')
    if detail:
        parts.append(detail)
    return ' '.join(parts)


class ConsoleTraceSession(TraceSession):
    """TraceSession subclass forwarding task.* and guard.* events to device streams."""

    def __init__(
        self,
        root: Path,
        *,
        device_id: str,
        log_store: DeviceLogStore,
        broadcaster: EventBroadcaster,
        task_name: str = '',
    ) -> None:
        super().__init__(root)
        self._device_id = device_id
        self._log_store = log_store
        self._broadcaster = broadcaster
        self._default_task = task_name
        self._narrator = StepNarrator(self._step)

    def write(self, event: str, **fields: Any) -> None:
        super().write(event, **fields)
        # The log pane shows steps (see narration.py); raw per-tick events stay in run.jsonl.
        self._narrator.feed(event, fields)
        if not (event.startswith('task.') or event.startswith('guard.')) or is_routine_trace(event, fields):
            return
        self._broadcaster.publish({
            'type': 'trace',
            'device_id': self._device_id,
            'event': event,
            'task': str(fields.get('task') or self._default_task or ''),
            'fields': _safe_json_value(fields),
        })

    def _step(self, *, level: str, task: str, message: str, event: str, fields: dict[str, Any]) -> None:
        self._log_store.append(
            self._device_id, level=level, logger_name='yys.step', task=task or self._default_task,
            message=message, kind='step', event=event, fields=fields,
        )


def is_routine_trace(event: str, fields: dict) -> bool:
    """Per-tick bookkeeping that the live log pane should not show."""
    if event == 'task.tick':
        return True
    return event == 'guard.checked' and decision_name(fields.get('decision')) == 'IGNORE'
