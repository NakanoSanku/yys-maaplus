"""Bounded Windows ADB subprocesses and native Maa controller jobs."""
from __future__ import annotations

import re
import os
import shutil
from dataclasses import dataclass, field
from functools import lru_cache
import subprocess
import threading
import time

from maa.controller import AdbController as MaaAdbController
from maa.define import Status
from . import metrics


class AdbError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(f'{code}: {message}')
        self.code = code


def run_command(command, *, runner=None, timeout=8, **options):
    options['creationflags'] = options.get('creationflags', 0) | getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    return (runner or subprocess.run)(command, timeout=timeout, **options)


def adb_result(command, *, runner=None, timeout=8, action='命令', binary=False):
    options = {} if binary else {'text': True, 'encoding': 'utf-8', 'errors': 'replace'}
    try:
        result = run_command(command, runner=runner, timeout=timeout, capture_output=True, **options)
    except FileNotFoundError as error:
        raise AdbError('ADB_NOT_FOUND', f'找不到 ADB 程序 {command[0]}') from error
    except subprocess.TimeoutExpired as error:
        raise AdbError('DAEMON_HUNG', f'ADB {action}超时') from error
    except OSError as error:
        raise AdbError('ADB_ERROR', f'无法运行 adb：{error}') from error
    if getattr(result, 'returncode', 0):
        message = result.stderr or (None if binary else result.stdout) or str(result.returncode)
        if isinstance(message, bytes):
            message = message.decode('utf-8', 'replace')
        message = message.strip()
        code = ('DEVICE_UNAUTHORIZED' if 'unauthorized' in message.lower()
                else 'DEVICE_OFFLINE' if any(word in message.lower() for word in ('offline', 'not found', 'no devices'))
                else 'ADB_ERROR')
        raise AdbError(code, f'ADB {action}失败：{message}')
    return result.stdout


def adb(command, *, runner=None, timeout=8):
    return adb_result(command, runner=runner, timeout=timeout).strip()


def wait_job(job, timeout_s=15):
    """Read native job status until completion without a background waiter."""
    if not hasattr(type(job), 'done') and not hasattr(job, 'done'):
        # Third-party providers may expose only a blocking wait.
        from concurrent.futures import Future
        result = Future()
        def wait_provider():
            try:
                result.set_result(job.wait())
            except Exception as error:
                result.set_exception(error)
        threading.Thread(target=wait_provider, daemon=True).start()
        try:
            return result.result(timeout=timeout_s)
        except TimeoutError as error:
            raise AdbError('DAEMON_HUNG', '控制器作业未在时限内完成') from error
    deadline = time.monotonic() + timeout_s
    while not job.done:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AdbError('DAEMON_HUNG', '控制器作业未在时限内完成')
        time.sleep(min(.01, remaining))
    return job


class BoundedAdbController(MaaAdbController):
    """MaaPlus uses Job.wait() for inputs as well as captures. Bound its native wait callback."""
    def __init__(self, *, adb_path, address, **kwargs):
        super().__init__(adb_path=adb_path, address=address, **kwargs)
        self.transport = str(adb_path), address

    def release(self):
        if getattr(self, '_handle', None) and self._own:
            super().__del__()
            self._handle = type(self._handle)()
            self._own = False

    def __del__(self):
        self.release()

    def _wait(self, maaid):
        deadline = time.monotonic() + 15
        while True:
            raw = self._status(maaid)
            if Status(raw).done:
                return raw
            if time.monotonic() >= deadline:
                raise AdbError('DAEMON_HUNG', '控制器作业未在 15 秒内完成')
            time.sleep(.01)


def release_controller(controller):
    release = getattr(controller, 'release', None) or getattr(controller, 'close', None)
    if callable(release):
        release()


@lru_cache(maxsize=64)
def adb_key(path):
    return os.path.normcase(os.path.abspath(shutil.which(str(path)) or str(path)))


def serial_key(address):
    host, sep, port = str(address or '').strip().rpartition(':')
    if sep and host.lower() in ('localhost', '127.0.0.1'):
        return '127.0.0.1:' + port
    return str(address or '').strip()


@dataclass
class _Endpoint:
    repair: threading.Lock = field(default_factory=threading.Lock)
    failures: int = 0
    healthy_at: float | None = None


_state_lock = threading.Lock()
_endpoints = {}
_daemon_locks = {}


def _endpoint(path, address):
    key = adb_key(path), serial_key(address)
    with _state_lock:
        if key not in _endpoints:
            _endpoints[key] = _Endpoint()
        return key, _endpoints[key]


def repair_transport(path, address, *, runner=None, offline=False):
    """After two consecutive transport timeouts repair the endpoint, escalating only if needed."""
    key, endpoint = _endpoint(path, address)
    with endpoint.repair:
        with _state_lock:
            endpoint.healthy_at = None
            endpoint.failures += 1
            if endpoint.failures < 2 and not offline:
                return False
            endpoint.failures = 0
        if (collector := metrics.active) is not None:
            collector.count('yys_adb_repairs_total')
        def attempt(*args):
            try:
                return adb([str(path), *args], runner=runner, timeout=5)
            except (AdbError, OSError):
                return None
        if ':' in address:
            attempt('disconnect', address)
            attempt('connect', address)
        if attempt('-s', address, 'get-state') == 'device':
            return True
        with _state_lock:
            daemon_lock = _daemon_locks.setdefault(key[0], threading.Lock())
        with daemon_lock:
            devices = attempt('devices')
            if devices is None or any(serial_key(row[0]) != key[1] and row[1] == 'device'
                                      for line in devices.splitlines() if len(row := line.split()) == 2):
                return False
            with _state_lock:
                cutoff = time.monotonic() - 60
                if any(server == key[0] and other != key[1] and state.healthy_at is not None
                       and state.healthy_at >= cutoff for (server, other), state in _endpoints.items()):
                    return False
            attempt('kill-server')
            if attempt('start-server') is None:
                return False
            if ':' in address:
                attempt('connect', address)
            return attempt('-s', address, 'get-state') == 'device'


def transport_ok(path, address):
    _, endpoint = _endpoint(path, address)
    with _state_lock:
        endpoint.failures = 0
        endpoint.healthy_at = time.monotonic()


def default_window_display(output):
    sections = re.split(r'(?m)^\s*Display:\s*mDisplayId=(\d+)\b', output)
    if len(sections) == 1:
        return output
    return next((section for key, section in zip(sections[1::2], sections[2::2]) if key == '0'), '')


def window_display_rotation(display):
    return (re.search(r'\bm(?:Current)?Rotation\s*=\s*(?:ROTATION_)?(270|180|90|[0-3])\b', display)
            or re.search(r'\brotation\s+([0-3])\b', display))


def check_and_repair_display(path, address, *, repair=False, runner=None):
    def shell(*args):
        return adb([str(path), '-s', address, 'shell', *args], runner=runner)

    def current():
        size_text = shell('wm', 'size')
        density_text = shell('wm', 'density')
        sizes = re.findall(r'(?:Physical|Override) size:\s*(\d+)x(\d+)', size_text)
        densities = re.findall(r'(?:Physical|Override) density:\s*(\d+)', density_text)
        if not sizes or not densities:
            raise ValueError(f'{address} 未能读取 wm size / wm density')
        display = default_window_display(shell('dumpsys', 'window', 'displays'))
        rotation = window_display_rotation(display)
        if rotation is None:
            rotation = re.search(r'SurfaceOrientation:\s*([0-3])', shell('dumpsys', 'input'))
        width, height = map(int, sizes[-1])
        orientation = int(rotation[1]) if rotation else 0
        orientation = orientation // 90 if orientation >= 90 else orientation
        logical = re.search(r'\bcur=(\d+)x(\d+)\b', display)
        if logical:
            width, height = map(int, logical.groups())
        elif orientation % 2:
            width, height = height, width
        natural_width, natural_height = map(int, sizes[0])
        return width, height, int(densities[-1]), natural_width < natural_height

    width, height, density, portrait = current()
    if (width, height, density) == (1280, 720, 240):
        return
    if not repair:
        raise ValueError(f'{address} 当前显示 {width}x{height} @ {density}dpi。请设置横屏 1280x720、240dpi，'
                         '或启用 [device].auto_repair_display 后重试')
    shell('settings', 'put', 'system', 'accelerometer_rotation', '0')
    shell('settings', 'put', 'system', 'user_rotation', '1' if portrait else '0')
    shell('wm', 'size', '720x1280' if portrait else '1280x720')
    shell('wm', 'density', '240')
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if current()[:3] == (1280, 720, 240):
            return
        time.sleep(.25)
    raise ValueError(f'{address} 修复显示后复核失败，请在模拟器内检查横屏设置')


def run_transport(operation, path, address):
    """Retry a read or connection only. Input jobs are never submitted twice."""
    for attempt in range(3):
        try:
            result = operation()
        except RuntimeError as error:
            if isinstance(error, AdbError) and error.code == 'DAEMON_HUNG':
                offline = False
            else:
                try:
                    state = adb([str(path), '-s', address, 'get-state'], timeout=3)
                except AdbError as state_error:
                    if state_error.code != 'DEVICE_OFFLINE':
                        raise error from state_error
                    state = 'offline'
                if state != 'offline':
                    raise
                offline = True
            if attempt == 2:
                raise
            repaired = repair_transport(path, address, offline=offline)
            if (offline or attempt == 1) and not repaired:
                raise
        else:
            transport_ok(path, address)
            return result
