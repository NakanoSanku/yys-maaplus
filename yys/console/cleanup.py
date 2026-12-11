"""Console wiring for automatic `.maaplus` cleanup: settings file, daily timer, status."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import threading
import time
from typing import Any, Callable

from ..maintenance import CleanupPolicy, run_cleanup, storage_usage
from .models import read_json, write_json
from .scheduler import parse_iso_dt

CLEANUP_INTERVAL_SECONDS = 24 * 3600
FIRST_RUN_DELAY_SECONDS = 120


class CleanupManager:
    """Runs the cleanup once shortly after start and then daily; one run at a time."""

    def __init__(self, workspace_dir: Path, *, on_finished: Callable[[dict[str, Any]], None] | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self._maaplus = workspace_dir / '.maaplus'
        self._path = self._maaplus / 'console/cleanup.json'
        self._on_finished = on_finished
        self._clock = clock
        self._usage_cache = None
        self._run_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- persisted settings -------------------------------------------------
    def _load(self) -> dict[str, Any]:
        try:
            raw = read_json(self._path, {})
        except (OSError, ValueError):
            raw = {}
        return raw if isinstance(raw, dict) else {}

    def _policy(self, raw: dict[str, Any]) -> CleanupPolicy:
        try:
            return CleanupPolicy.from_dict(raw.get('policy'))
        except ValueError:
            return CleanupPolicy()

    def status(self) -> dict[str, Any]:
        with self._state_lock:
            raw = self._load()
            instant = time.monotonic()
            if self._usage_cache is None or instant - self._usage_cache[0] >= 60:
                self._usage_cache = instant, storage_usage(self._maaplus) if self._maaplus.is_dir() else {}
            usage = dict(self._usage_cache[1])
        return {
            'enabled': bool(raw.get('enabled', True)),
            'policy': asdict(self._policy(raw)),
            'defaults': asdict(CleanupPolicy()),
            'last_result': raw.get('last_result'),
            'running': self._run_lock.locked(),
            'usage': usage,
        }

    def save_settings(self, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValueError('清理设置格式不正确')
        enabled = payload.get('enabled', True)
        if not isinstance(enabled, bool):
            raise ValueError('enabled 必须是 true 或 false')
        policy = CleanupPolicy.from_dict(payload.get('policy') or {})
        with self._state_lock:
            raw = self._load()
            raw['enabled'] = enabled
            raw['policy'] = asdict(policy)
            write_json(self._path, raw)
        return self.status()

    # --- running ------------------------------------------------------------
    def run_now(self, *, dry_run: bool = False) -> dict[str, Any]:
        if not self._run_lock.acquire(blocking=False):
            raise RuntimeError('清理正在进行，请稍后再试')
        try:
            with self._state_lock:
                policy = self._policy(self._load())
            result = run_cleanup(self._maaplus, policy, dry_run=dry_run, now=self._clock()).to_dict()
            if not dry_run:
                with self._state_lock:
                    raw = self._load()
                    self._usage_cache = None
                    raw['last_result'] = {k: v for k, v in result.items() if k != 'actions'}
                    write_json(self._path, raw)
                if self._on_finished is not None:
                    try:
                        self._on_finished(result)
                    except Exception:
                        pass
            return result
        finally:
            self._run_lock.release()

    def start_background(self) -> None:
        with self._state_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name='console-cleanup', daemon=True)
            self._thread.start()

    def stop_background(self) -> None:
        self._stop.set()
        with self._state_lock:
            thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        with self._state_lock:
            if self._thread is thread and (thread is None or not thread.is_alive()):
                self._thread = None

    def _remaining_interval(self, last_result: Any) -> float:
        if not isinstance(last_result, dict) or last_result.get('dry_run'):
            return 0
        try:
            finished = parse_iso_dt(last_result.get('finished_at'))
            if finished is not None:
                elapsed = max(0, self._clock() - finished.timestamp())
                return max(0, CLEANUP_INTERVAL_SECONDS - elapsed)
        except (ValueError, OSError, OverflowError):
            pass
        return 0

    def _loop(self) -> None:
        delay = FIRST_RUN_DELAY_SECONDS
        while not self._stop.wait(delay):
            with self._state_lock:
                raw = self._load()
            delay = CLEANUP_INTERVAL_SECONDS
            if not raw.get('enabled', True):
                continue
            remaining = self._remaining_interval(raw.get('last_result'))
            if remaining > 0:
                delay = remaining
                continue
            try:
                self.run_now()
            except Exception:
                pass
