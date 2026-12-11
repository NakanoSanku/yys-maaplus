"""Thread-safe log capture, bounded ring buffers, trace forwarding, and WS broadcast."""
from __future__ import annotations

import asyncio
import gzip
from collections import deque
from contextlib import contextmanager
from datetime import datetime
import json
import logging
from pathlib import Path
import threading
import time
import traceback
from typing import Any
import uuid

from ..logic import FailureReports
from ..narration import TaskTraceSession, decision_name, diagnostic_record
from ..atomic_io import atomic_write_bytes


_LOG_CONTEXT = threading.local()
_THREAD_ROUTES_LOCK = threading.Lock()
_THREAD_ROUTES: dict[int, tuple[str, str, 'DeviceLogStore', str]] = {}
_LOGGER_NAMES = ('maaplus', 'yys')
DEVELOPER_LOG_FILE = 'developer-log.json.gz'
MAX_ARCHIVED_LOGS = 2000
_TRACEBACK_LIMIT = 16000
_TRACE_SAMPLE_INTERVAL = 5
_MAX_TRACE_KEYS = 2048
_TRACE_FIELDS = {
    'recognition': ('name', 'type', 'hit', 'box', 'elapsed_ms', 'image_sha256', 'scope'),
    'controller.action': ('action', 'point', 'duration_ms', 'pre_delay_ms', 'post_delay_ms', 'image_sha256'),
    'task.requested': ('priority', 'trigger'),
    'task.tick': ('attempt', 'result', 'handler_ms', 'tick_ms'),
    'task.phase': ('phase',),
    'task.progress': ('completed', 'target', 'attacks', 'victories', 'settlements', 'give_ups'),
    'navigation.scene': ('scene',),
    'preset.observed': ('step',),
    'guard.checked': ('guard', 'decision', 'priority'),
    'guard.handled': ('guard', 'decision', 'consecutive'),
    'battle.defeat': ('name', 'hit', 'box', 'image_sha256'),
}


def exception_log_fields(error: BaseException) -> dict[str, str]:
    return {
        'error_type': type(error).__name__,
        'traceback': ''.join(traceback.format_exception(type(error), error, error.__traceback__))[-_TRACEBACK_LIMIT:],
    }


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


_SEARCH_KEYS = ('message', 'logger', 'task', 'event', 'run_id', 'device_id', 'kind', 'level', 'ts')
_LEVEL_LABELS = {'DEBUG': '调试', 'INFO': '信息', 'WARNING': '警告', 'ERROR': '错误', 'CRITICAL': '严重'}


def _entry_matches_needle(entry: dict[str, Any], needle: str, *, multiword: bool, in_empty_json: bool) -> bool:
    localized_level = _LEVEL_LABELS.get(entry.get('level'), '')
    if needle in localized_level:
        return True
    if not multiword:
        for key in _SEARCH_KEYS:
            value = entry.get(key)
            if value is not None and needle in str(value).lower():
                return True
        fields = entry.get('fields')
        if not fields:
            return in_empty_json
        return needle in json.dumps(fields, ensure_ascii=False, separators=(',', ':')).lower()
    joined = ' '.join(str(entry.get(key, '')) for key in _SEARCH_KEYS[:-1]).lower()
    joined += f' {localized_level} {entry.get("ts", "")}'
    if needle in joined:
        return True
    fields = entry.get('fields')
    context = '{}' if not fields else json.dumps(fields, ensure_ascii=False, separators=(',', ':')).lower()
    return needle in (joined + ' ' + context)


def filter_log_entries(entries: list[dict[str, Any]], *, after_seq: int = 0, limit: int = 500, level: str = '',
                       task: str = '', search: str = '', run_id: str = '',
                       kind: str = '',
                       _monotonic_seq: bool = False) -> list[dict[str, Any]]:
    levels = {value for part in level.split(',') if (value := part.strip().upper())}
    task_filter = task.strip()
    needle = search.strip().lower()
    run_filter = run_id.strip()
    multiword = ' ' in needle if needle else False
    in_empty_json = (needle in '{}') if needle else False
    filtered: list[dict[str, Any]] = []
    if limit > 0:
        for entry in reversed(entries):
            if entry['seq'] <= after_seq:
                if _monotonic_seq:
                    break
                continue
            if levels and entry['level'] not in levels:
                continue
            if kind == 'step' and entry.get('kind') != 'step' and entry['level'] not in ('WARNING', 'ERROR', 'CRITICAL'):
                continue
            if task_filter and entry['task'] != task_filter:
                continue
            if run_filter and entry.get('run_id') != run_filter:
                continue
            if needle and not _entry_matches_needle(entry, needle, multiword=multiword, in_empty_json=in_empty_json):
                continue
            filtered.append(entry)
            if len(filtered) >= limit:
                break
        filtered.reverse()
        return filtered
    for entry in entries:
        if entry['seq'] <= after_seq:
            continue
        if levels and entry['level'] not in levels:
            continue
        if kind == 'step' and entry.get('kind') != 'step' and entry['level'] not in ('WARNING', 'ERROR', 'CRITICAL'):
            continue
        if task_filter and entry['task'] != task_filter:
            continue
        if run_filter and entry.get('run_id') != run_filter:
            continue
        if needle and not _entry_matches_needle(entry, needle, multiword=multiword, in_empty_json=in_empty_json):
            continue
        filtered.append(entry)
    return filtered


def format_log_text(entries: list[dict[str, Any]]) -> str:
    lines = []
    for entry in entries:
        task_tag = f"[{entry['task']}] " if entry['task'] else ''
        event_tag = f" [{entry['event']}]" if entry['event'] else ''
        run_tag = f" run={entry['run_id']}" if entry.get('run_id') else ''
        lines.append(f"{entry['ts']} {entry['level']:<8} #{entry['seq']} {entry['logger']}{event_tag}"
                     f" device={entry['device_id']}{run_tag} {task_tag}{entry['message']}")
        fields = {key: value for key, value in entry.get('fields', {}).items() if key != 'traceback'}
        if fields:
            lines.append('  ' + json.dumps(fields, ensure_ascii=False))
        if stack := entry.get('fields', {}).get('traceback'):
            lines.append(str(stack).rstrip())
    return '\n'.join(lines) + ('\n' if lines else '')


class EventBroadcaster:
    """Non-blocking asyncio queue broadcaster safe to call from synchronous worker threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._clients: dict[str, tuple[asyncio.Queue[dict[str, Any]], str | None, bool]] = {}
        self._log_subscriptions: dict[str, tuple[str, str, frozenset[str]]] = {}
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
            self._log_subscriptions.pop(client_id, None)

    def subscribe_logs(self, client_id, subscription):
        with self._lock:
            if client_id in self._clients:
                self._log_subscriptions[client_id] = subscription

    @staticmethod
    def accepts_log(subscription, event):
        if subscription is None or event['type'] not in ('log', 'log_backlog'):
            return True
        device_id, mode, levels = subscription
        if event.get('device_id') != device_id:
            return False
        if event['type'] == 'log_backlog':
            return True
        entry = event['entry']
        level = entry.get('level')
        return ((not levels or level in levels)
                and (mode == 'all' or entry.get('kind') == 'step' or level in ('WARNING', 'ERROR', 'CRITICAL')))

    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def needs_full_progress(self, device_id: str) -> bool:
        with self._lock:
            return any(not compact and device in (None, device_id) for _, device, compact in self._clients.values())

    @staticmethod
    def push(target: asyncio.Queue[dict[str, Any]], event: dict[str, Any]) -> None:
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
            if event['type'] == 'log' and not any(
                self.accepts_log(self._log_subscriptions.get(client), event) for client in self._clients
            ):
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
            clients = [(*client, self._log_subscriptions.get(key)) for key, client in self._clients.items()]
            overflowed = self._overflowed
            self._overflowed = False
            self._scheduled = False
        for event, legacy_progress_only in pending:
            for target, device, compact, logs in clients:
                if compact and legacy_progress_only:
                    continue
                if not self.accepts_log(logs, event):
                    continue
                if device is None or event.get('device_id') in (None, device):
                    self.push(target, event)
        if overflowed:
            for target, _device, _compact, _logs in clients:
                self.push(target, {'type': 'resync_required'})


class DeviceLogStore:
    """Bounded per-device log & trace ring buffer for real-time streaming and late joiners."""

    def __init__(self, broadcaster: EventBroadcaster, *, max_entries: int = 20000) -> None:
        self._lock = threading.Lock()
        self._broadcaster = broadcaster
        self._max_entries = max_entries
        self._buffers: dict[str, deque[dict[str, Any]]] = {}
        self._seq = 0

    def entry_count(self) -> int:
        with self._lock:
            return sum(len(buffer) for buffer in self._buffers.values())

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
        kind: str = '',
    ) -> list[dict[str, Any]]:
        with self._lock:
            buf = list(self._buffers.get(device_id, ()))
        return filter_log_entries(buf, after_seq=after_seq, limit=limit, level=level,
                                  task=task, search=search, run_id=run_id, kind=kind, _monotonic_seq=True)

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
            fields = {'file': record.pathname, 'line': record.lineno, 'thread': record.threadName}
            if record.exc_info and record.exc_info[1] is not None:
                error = record.exc_info[1]
                cause = f'{type(error).__name__}: {error}'
                if cause not in message:
                    message += f' · {cause}'
                fields.update(exception_log_fields(error))
            store.append(
                device_id,
                level=record.levelname,
                logger_name=record.name,
                task=task_name,
                message=message,
                kind='log',
                fields=fields,
                ts=datetime.fromtimestamp(record.created).astimezone().isoformat(timespec='milliseconds'),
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
    """Stream task steps and sampled developer events, then save the run's log tail."""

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
        self._samples: dict[tuple[str, str, str], tuple[Any, float]] = {}
        self._sample_lock = threading.Lock()
        self.reports = FailureReports(self._step)
        super().__init__(root, emit=self.reports, task_name=task_name, run_id=run_id, emit_event=self._event,
                         device_id=device_id)

    def _step(self, *, level: str, task: str, message: str, event: str, fields: dict[str, Any]) -> None:
        self._log_store.append(
            self._device_id, level=level, logger_name='yys.step', task=task,
            message=message, kind='step', event=event, fields=fields, run_id=self.run_id,
        )

    def _sample(self, task: str, event: str, key: str, value: Any) -> bool:
        sample = (task, event, key)
        now = time.monotonic()
        with self._sample_lock:
            previous = self._samples.get(sample)
            if previous and previous[0] == value and now - previous[1] < _TRACE_SAMPLE_INTERVAL:
                return False
            if sample not in self._samples and len(self._samples) >= _MAX_TRACE_KEYS:
                self._samples.pop(next(iter(self._samples)))
            self._samples[sample] = (value, now)
            return True

    def _publish_trace(self, event: str, task: str, message: str, fields: dict[str, Any],
                       *, level: str = 'DEBUG') -> None:
        self._log_store.append(self._device_id, level=level, logger_name='yys.trace', task=task,
                               message=message, kind='trace', event=event, fields=fields, run_id=self.run_id)

    def _event(self, event: str, fields: dict[str, Any], default_task: str) -> None:
        keys = _TRACE_FIELDS.get(event)
        if keys is None:
            return
        task = str(fields.get('task') or default_task)
        data = {key: fields[key] for key in keys if fields.get(key) is not None}
        level = 'DEBUG'
        if event == 'recognition':
            name = str(fields.get('name') or fields.get('type') or 'recognition')
            hit = bool(fields.get('hit'))
            if not self._sample(task, event, name, hit):
                return
            result = 'HIT' if hit else 'MISS'
            elapsed = data.get('elapsed_ms')
            message = f'{name} {result}' + (f' · {elapsed} ms' if elapsed is not None else '')
        elif event == 'controller.action':
            action = data.get('action')
            if action == 'swipe' and (points := fields.get('points')):
                data['points'] = [points[0], points[-1]]
                message = f'swipe {points[0]} → {points[-1]}'
            else:
                message = ' '.join(str(data[key]) for key in ('action', 'point') if key in data)
        elif event == 'task.tick':
            result = data['result'] = decision_name(fields.get('result'))
            if not self._sample(task, event, '', (result, data.get('attempt'))):
                return
            elapsed = data.get('tick_ms')
            message = result + (f' · {elapsed} ms' if elapsed is not None else '')
        elif event.startswith('guard.'):
            decision = data['decision'] = decision_name(fields.get('decision'))
            guard = str(data.get('guard') or '')
            if event == 'guard.checked' and decision != 'ABORT':
                return
            level = 'WARNING' if decision == 'ABORT' else 'DEBUG'
            message = f'{guard} {decision}'.strip()
        else:
            if not data or not self._sample(task, event, '', data):
                return
            message = ' · '.join(f'{key}={value}' for key, value in data.items())
        self._publish_trace(event, task, message, data, level=level)

    def failure_report(self, task_name: str, error: BaseException, *, attempts: int) -> Path:
        fields = {**exception_log_fields(error), 'attempts': attempts}
        try:
            report = super().failure_report(task_name, error, attempts=attempts)
            fields['report_path'] = str(report)
            return report
        finally:
            self._publish_trace('task.exception', task_name, f'{type(error).__name__}: {error}', fields, level='ERROR')

    def close(self) -> None:
        if self._closed:
            return
        try:
            super().close()
        finally:
            entries = self._log_store.query(self._device_id, limit=MAX_ARCHIVED_LOGS, run_id=self.run_id)
            if entries and (getattr(self, 'archive_developer_log', False) or self.verbose or self._had_failure):
                try:
                    data = json.dumps(entries, ensure_ascii=False, separators=(',', ':')).encode()
                    atomic_write_bytes(self.directory / DEVELOPER_LOG_FILE, gzip.compress(data, compresslevel=6, mtime=0))
                except OSError:
                    logging.getLogger(__name__).warning('保存开发日志归档失败', exc_info=True)
