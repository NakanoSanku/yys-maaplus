"""Sample console resources and checkpoint a growing SQLite WAL."""

from collections import Counter, deque
from contextlib import closing
from datetime import datetime, timedelta, timezone
import logging
import os
from pathlib import Path
import sqlite3
from threading import Event, Lock, Thread, active_count


logger = logging.getLogger(__name__)


def process_sample():
    try:
        from psutil import AccessDenied, Process
    except ImportError:
        Process = None
    if Process is not None:
        try:
            process = Process()
            handles = process.num_handles() if os.name == 'nt' else process.num_fds()
            return {'rss_bytes': process.memory_info().rss, 'handles': handles, 'threads': process.num_threads()}
        except (AccessDenied, OSError, AttributeError):
            pass
    if os.name == 'nt':
        from ctypes import POINTER, WinDLL, byref
        from ctypes.wintypes import BOOL, DWORD, HANDLE

        from .console.studio_devices import process_usage

        kernel = WinDLL('kernel32', use_last_error=True)
        kernel.GetCurrentProcess.restype = HANDLE
        kernel.GetProcessHandleCount.argtypes = (HANDLE, POINTER(DWORD))
        kernel.GetProcessHandleCount.restype = BOOL
        handles = DWORD()
        count = handles.value if kernel.GetProcessHandleCount(kernel.GetCurrentProcess(), byref(handles)) else None
        _, resident = process_usage(os.getpid())
        return {'rss_bytes': resident, 'handles': count, 'threads': active_count()}
    try:
        pages = int(Path('/proc/self/statm').read_text().split()[1])
        handles = sum(1 for _ in Path('/proc/self/fd').iterdir())
        return {'rss_bytes': pages * os.sysconf('SC_PAGESIZE'), 'handles': handles, 'threads': active_count()}
    except (OSError, IndexError, ValueError):
        return {'rss_bytes': None, 'handles': None, 'threads': active_count()}


def _rendering_advice(vendor, engine):
    if vendor == 'mumu' and engine == 'Vulkan':
        mode = '在 MuMu 的性能设置中可试用 DirectX 兼容模式'
    elif vendor == 'mumu' and engine and engine.startswith('DirectX'):
        mode = '显卡支持时可在 MuMu 的性能设置中试用 Vulkan'
    elif vendor == 'ld' and engine == 'OpenGL':
        mode = '在雷电的图形设置中可试用 DirectX'
    elif vendor == 'ld' and engine and engine.startswith('DirectX'):
        mode = '在雷电的图形设置中可试用 OpenGL'
    else:
        mode = '可在模拟器图形设置中试用其他渲染模式'
    return mode + '。请核对宿主显卡驱动，以及模拟器是否选用了高性能显卡。'


def rendering_health(workspace, device_id, *, now=None, vendor='', engine=None):
    """Report confirmed recovery events and collapse repeating freeze samples within a run."""
    from .console.history_index import read_anomaly_runs
    from .viewport import VIEWPORT_BLACK, VIEWPORT_RECOVERED

    now = now or datetime.now(timezone.utc)
    last_day = (now - timedelta(days=1)).timestamp()
    try:
        runs = read_anomaly_runs(Path(workspace), device=device_id,
                                 since=(now - timedelta(days=7)).timestamp(), until=now.timestamp())
    except (OSError, sqlite3.Error, ValueError):
        runs = None
    blackouts = frozen_runs = recovered = incidents_24h = 0
    seen = set()
    for run_id, stamp, rows in runs or ():
        if run_id and run_id in seen:
            continue
        seen.add(run_id)
        counts = Counter()
        for row in rows:
            if (isinstance(row, dict) and isinstance(row.get('type'), str)
                    and type(row.get('count')) is int and row['count'] > 0):
                counts[row['type']] += row['count']
        black, frozen = counts[VIEWPORT_BLACK], int(counts['SCREEN_FROZEN_NO_INPUT'] > 0)
        blackouts += black
        frozen_runs += frozen
        recovered += min(black, counts[VIEWPORT_RECOVERED]) + min(frozen, counts['SCREEN_FROZEN_RECOVERED'])
        if stamp >= last_day:
            incidents_24h += max(black, frozen)
    total = blackouts + frozen_runs
    return {'available': runs is not None, 'blackouts_7d': blackouts, 'frozen_runs_7d': frozen_runs,
            'recovered_7d': recovered, 'recovery_rate': recovered / total if total else None,
            'incidents_24h': incidents_24h, 'warning': incidents_24h >= 2,
            'suggestion': _rendering_advice(vendor, engine) if incidents_24h >= 2 else ''}


class HealthMonitor:
    def __init__(self, workspace, activity, *, collector=lambda: None, sampler=process_sample,
                 interval_seconds=300, wal_limit=32 * 1024**2):
        self.database = Path(workspace) / '.maaplus/console/history.db'
        self.wal = self.database.with_name(self.database.name + '-wal')
        self.activity = activity
        self.collector = collector
        self.sampler = sampler
        self.interval_seconds = interval_seconds
        self.wal_limit = wal_limit
        self.samples = deque(maxlen=6)
        self.stop = Event()
        self.lock = Lock()
        self.checkpoint_lock = Lock()
        self.thread = None
        self.last = {}
        self.warned = set()

    def start(self):
        if self.thread is None:
            self.thread = Thread(name='yys-health', target=self._loop, daemon=True)
            self.thread.start()

    def close(self):
        self.stop.set()
        if self.thread is not None:
            self.thread.join()

    def _loop(self):
        while not self.stop.is_set():
            try:
                self.sample(maintain=True)
            except (OSError, ValueError, RuntimeError, sqlite3.Error):
                logger.exception('控制台资源自检失败')
            if self.stop.wait(self.interval_seconds):
                break

    def _wal_bytes(self):
        try:
            return self.wal.stat().st_size
        except FileNotFoundError:
            return 0
        except OSError:
            return None

    def _checkpoint(self):
        try:
            uri = self.database.resolve().as_uri() + '?mode=rw'
            with closing(sqlite3.connect(uri, uri=True, timeout=.2)) as database:
                busy, _, _ = database.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
            return 'busy' if busy else 'truncated'
        except (OSError, sqlite3.Error):
            return 'unavailable'

    def _growth(self, field, threshold):
        if len(self.samples) != self.samples.maxlen:
            return False
        values = [sample[field] for sample in self.samples]
        return (all(value is not None for value in values) and values[-1] - values[0] > threshold
                and all(after > before for before, after in zip(values, values[1:])))

    def sample(self, *, maintain=False):
        process = self.sampler()
        usage = self.activity()
        size = self._wal_bytes()
        checkpoint = 'unavailable' if size is None else None
        if maintain and size is not None and size > self.wal_limit and self.checkpoint_lock.acquire(blocking=False):
            try:
                checkpoint = self._checkpoint()
                size = self._wal_bytes()
            finally:
                self.checkpoint_lock.release()
        with self.lock:
            previous = self.samples[-1] if self.samples else {}
            if maintain:
                self.samples.append({**process, 'orphan_workers': usage['orphan_workers']})
            warnings = []
            if self._growth('rss_bytes', 64 * 1024**2):
                warnings.append('memory_growth')
            if self._growth('handles', 128):
                warnings.append('handle_growth')
            if set(previous.get('orphan_workers', ())) & set(usage['orphan_workers']):
                warnings.append('orphan_workers')
            if checkpoint is None:
                checkpoint = self.last.get('wal_checkpoint', '')
            if size is not None and size > self.wal_limit:
                warnings.append('wal_growth')
            if maintain:
                for warning in set(warnings) - self.warned:
                    logger.warning('控制台资源自检告警 %s', warning, extra={'health_warning': warning})
                self.warned = set(warnings)
            result = {**process, **usage, 'wal_bytes': size, 'wal_checkpoint': checkpoint,
                      'warnings': warnings, 'sampled_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
            self.last = result
        if (collector := self.collector()) is not None:
            for field in ('rss_bytes', 'handles', 'threads', 'wal_bytes', 'queue_items', 'log_entries'):
                collector.gauge('yys_health_' + field, result[field])
        return result
