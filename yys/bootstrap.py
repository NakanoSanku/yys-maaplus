"""The only live entry point. Importing this module never discovers or connects devices."""

from __future__ import annotations

import hashlib
import math
import os
import random
import re
import shutil
import subprocess
import threading
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from functools import partial
from pathlib import Path
from maa.controller import AdbController
from maa.define import MaaAdbInputMethodEnum, MaaAdbScreencapMethodEnum
from maa.resource import Resource
from maa.tasker import Tasker
from maa.toolkit import Toolkit
from maaplus import ClickConfig, GuardResult, InteractionConfig, point, SwipeConfig, timing
from maaplus.dev import TraceSession
from .guards import register_guards
from .narration import TaskTraceSession
from .navigation import NavigationApp, create_navigator
from .recognition import register
from .task_runtime import LiveRuntime, TaskRuntime


# ── 拟人点击与滑动 ──────────────────────────────────────────────
# 短按随机点、短延迟；滑动采用旧 actions.js 的小弯曲三次贝塞尔。

def human_path(rng=None, samples=40):
    rng = rng or random.Random()
    if samples < 2:
        raise ValueError('samples must be >= 2')

    def interpolate(points):
        result = []
        for start, end in zip(points, points[1:]):
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = math.hypot(dx, dy)
            if length == 0:
                result.extend((start, end))
                continue
            bend = rng.choice((-1, 1)) * min(22, max(3, length * rng.uniform(.012, .028)))
            control_start = (start[0] + dx * .27 - dy / length * bend, start[1] + dy * .27 + dx / length * bend)
            control_end = (start[0] + dx * .73 - dy / length * bend, start[1] + dy * .73 + dx / length * bend)
            for index in range(samples):
                progress = index / (samples - 1)
                progress = progress * progress * (3 - 2 * progress)
                position = tuple(round((1-progress)**3 * start[axis] + 3*(1-progress)**2*progress*control_start[axis] + 3*(1-progress)*progress*progress*control_end[axis] + progress**3*end[axis]) for axis in (0, 1))
                result.append((min(1279, max(0, position[0])), min(719, max(0, position[1]))))
        return tuple(result)
    return interpolate


def create_interaction():
    return InteractionConfig(
        click=ClickConfig(resolver=point.random(padding=.15), duration=timing.random(40, 90),
                          pre_delay=timing.random(50, 100), post_delay=timing.random(200, 400)),
        swipe=SwipeConfig(interpolation=human_path(), duration=timing.random(400, 650),
                          post_delay=timing.random(250, 450)),
        action_interval=timing.random(60, 120))


# ── 启动 ────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parents[1]
RESOURCE = ROOT / 'resource'


def load_resource(path=RESOURCE):
    resource = Resource()
    if not resource.post_bundle(str(path)).wait().succeeded:
        raise RuntimeError(f'资源加载失败: {path}')
    resource.color_templates = register(resource, path / 'image')
    return resource


class QueueResourceCache:
    """Reuse one device's loaded bundle while its files are unchanged."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else RESOURCE
        self.clear()

    def clear(self):
        self._resource = None
        self._signature = None

    def _file_signature(self):
        files = []
        directories = [self.path]
        while directories:
            with os.scandir(directories.pop()) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        directories.append(entry.path)
                    elif entry.is_file():
                        info = entry.stat()
                        files.append((entry.path, info.st_mtime_ns, info.st_size))
        return tuple(sorted(files))

    def __call__(self):
        try:
            signature = self._file_signature()
        except OSError:
            # An edit during the scan may invalidate the snapshot. Let the loader
            # report failures and try reuse again at the next queue item.
            self.clear()
            return load_resource(self.path)
        if self._resource is not None and signature == self._signature:
            return self._resource
        self.clear()
        resource = load_resource(self.path)
        # Runtime.close owns resources with an explicit close hook.
        if not callable(getattr(resource, 'close', None)):
            self._signature = signature
            self._resource = resource
        return resource


def resolution_guard(tick, *, observe=None):
    if observe is not None:
        observe(tick.image, tick.context.task_name)
    if tick.image.shape[:2] != (720, 1280):
        raise ValueError(f'资源需要 1280x720 横屏截图，当前 {tick.image.shape}')
    if isinstance(trace := getattr(tick.runtime, 'trace', None), TaskTraceSession):
        trace.observe_frame(tick.image, tick.context.task_name)
    return GuardResult.IGNORE


def connect_device(settings, *, serial=None):
    """An explicit address bypasses Toolkit discovery, including emulator aliases."""
    address = serial or settings.device.serial
    adb_path = shutil.which(settings.device.adb_path) or settings.device.adb_path
    if address:
        controller = AdbController(
            adb_path=adb_path, address=address,
            screencap_methods=MaaAdbScreencapMethodEnum.Default,
            input_methods=MaaAdbInputMethodEnum.Default,
        )
    else:
        devices = Toolkit.find_adb_devices()
        if len(devices) != 1:
            addresses = ', '.join(device.address for device in devices) or '(none)'
            raise RuntimeError(
                f'需要 --serial 或 device.serial；发现地址: {addresses}。'
                '多个地址可能是同一个模拟器的别名（例如 emulator-5554 与 127.0.0.1:端口），'
                '不能据此认定是多个独立设备。'
            )
        device = devices[0]
        address = device.address
        adb_path = device.adb_path
        controller = AdbController(
            adb_path=adb_path, address=address, config=device.config,
            screencap_methods=device.screencap_methods, input_methods=device.input_methods,
        )
    if not controller.post_connection().wait().succeeded:
        raise RuntimeError(f'连接失败: {address} (adb={adb_path})；请检查地址和 adb 路径')
    if not controller.set_screenshot_target_long_side(1280):
        raise RuntimeError('设置截图长边 1280 失败')
    return controller, address, adb_path


class QueueConnectionCache:
    """Reuse a verified controller for the lifetime of one device lease."""

    def __init__(self):
        self._connection = None

    def clear(self):
        self._connection = None

    def __call__(self, settings, *, serial=None):
        address = serial or settings.device.serial
        adb = shutil.which(settings.device.adb_path) or settings.device.adb_path
        connection = self._connection
        if connection is not None and connection[1:] == (address, adb):
            controller = connection[0]
            try:
                alive = controller.connected and controller.post_screencap().wait().succeeded
            except Exception:
                alive = False
            if alive:
                return connection

        self.clear()
        connection = connect_device(settings, serial=serial)
        # A runtime owns controllers with an explicit close hook.
        if address and not callable(getattr(connection[0], 'close', None)):
            self._connection = connection
        return connection


def resolve_package(settings, address, adb_path):
    if settings.device.package:
        return settings
    try:
        result = subprocess.run(
            [str(adb_path), '-s', address, 'shell', 'dumpsys', 'activity', 'activities'],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(f'读取 {address} 前台包名失败；请检查 adb 或设置 device.package') from error
    for line in result.stdout.splitlines():
        if 'mResumedActivity' not in line and 'topResumedActivity' not in line:
            continue
        match = re.search(r'\b(com\.[\w.]+)/', line)
        if match and (match[1].startswith('com.netease.onmyoji') or match[1] == 'com.tencent.tmgp.yys.zqb'):
            return replace(settings, device=replace(settings.device, package=match[1]))
    raise RuntimeError('无法识别前台阴阳师包名；请设置 device.package（腾讯渠道: com.tencent.tmgp.yys.zqb）')


_LEASE_GUARD = threading.Lock()
_ACTIVE_LEASES: set[Path] = set()
_INVALID_SERIAL_VALUES = {'', 'unknown', 'null', 'none', '0'}


def _valid_serial_value(text):
    value = str(text or '').strip().splitlines()[0].strip() if str(text or '').strip() else ''
    lowered = value.lower()
    if lowered in _INVALID_SERIAL_VALUES:
        return ''
    if lowered.startswith('error:') or lowered.startswith('adb:'):
        return ''
    return value


def resolve_device_identity(address, adb_path='adb', *, runner=None):
    """Resolve one stable identity for an emulator across its ADB address aliases."""
    normalized = str(address or '').strip()
    if not normalized:
        return ''
    resolved_adb = shutil.which(str(adb_path)) or str(adb_path or 'adb')
    exec_run = runner or subprocess.run
    # Live 2026-11-14 (MuMu): ro.serialno and ro.boot.serialno are empty and get-serialno
    # echoes the queried address, so 127.0.0.1:16384 and emulator-5554 looked like two
    # devices and got two leases. android_id is the same through every alias of one instance.
    probes = (
        ('', [resolved_adb, '-s', normalized, 'shell', 'getprop', 'ro.serialno']),
        ('', [resolved_adb, '-s', normalized, 'shell', 'getprop', 'ro.boot.serialno']),
        ('android:', [resolved_adb, '-s', normalized, 'shell', 'settings', 'get', 'secure', 'android_id']),
    )
    for prefix, command in probes:
        try:
            result = exec_run(
                command, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if getattr(result, 'returncode', 0) != 0:
            continue
        candidate = _valid_serial_value(getattr(result, 'stdout', ''))
        if candidate and candidate != normalized:
            return prefix + candidate
    return normalized


def _lease_path(identity=None):
    if not identity:
        return ROOT / '.maaplus/device.lock'
    normalized = str(identity).strip()
    digest = hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:16]
    prefix = re.sub(r'[^A-Za-z0-9._-]+', '_', normalized).strip('_')[:24] or 'device'
    return ROOT / '.maaplus/leases' / f'{prefix}-{digest}.lock'


class DeviceLeaseBusy(RuntimeError):
    pass


@contextmanager
def device_lease(identity=None):
    """One live owner per device identity, excluding aliases of the same emulator."""
    path = _lease_path(identity)
    path.parent.mkdir(parents=True, exist_ok=True)
    resolved = path.resolve()
    detail = f' ({identity})' if identity else ''
    with _LEASE_GUARD:
        if resolved in _ACTIVE_LEASES:
            raise DeviceLeaseBusy(f'另一个 live 进程或任务正在使用设备{detail}；本次未连接设备')
        _ACTIVE_LEASES.add(resolved)
    try:
        with path.open('a+b') as lease:
            if path.stat().st_size == 0:
                lease.write(b'0')
                lease.flush()
            lease.seek(0)
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise DeviceLeaseBusy(f'另一个 live 进程正在使用设备{detail}；本次未连接设备') from error
            try:
                yield
            finally:
                lease.seek(0)
                if os.name == 'nt':
                    msvcrt.locking(lease.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lease.fileno(), fcntl.LOCK_UN)
    finally:
        with _LEASE_GUARD:
            _ACTIVE_LEASES.discard(resolved)


@contextmanager
def create_app(settings, *, serial=None, debug_images='on_failure', trace=None, workspace_dir=None,
               skip_connect=None):
    """Yield None if the optional callback can finish using confirmed device state alone."""
    from .persistence import initialize_device_state, journal_scope

    workspace = Path(workspace_dir or Path.cwd()).resolve()
    explicit = (serial or settings.device.serial).strip()
    adb_path = shutil.which(settings.device.adb_path) or settings.device.adb_path
    with ExitStack() as leases, ExitStack() as stack:
        if explicit:
            identity = resolve_device_identity(explicit, adb_path)
            leases.enter_context(device_lease(identity))
            state_root = None
            if skip_connect is not None and identity and identity != explicit:
                state_root = initialize_device_state(workspace, identity)
                if skip_connect(state_root):
                    yield None
                    return
            app = stack.enter_context(
                _create_app(settings, serial=explicit, debug_images=debug_images, trace=trace)
            )
            if identity == explicit:
                # A TCP address may only expose its real identity after ADB connects.
                connected_identity = resolve_device_identity(explicit, adb_path)
                if connected_identity != identity:
                    leases.enter_context(device_lease(connected_identity))
                    identity = connected_identity
            if state_root is None:
                state_root = initialize_device_state(workspace, identity)
            stack.enter_context(journal_scope(state_root))
            yield app
            return
        leases.enter_context(device_lease())
        app, resolved_address, resolved_adb = _build_app(
            settings, serial=serial, debug_images=debug_images, trace=trace,
        )
        stack.enter_context(app)
        identity = resolve_device_identity(resolved_address, resolved_adb)
        if identity:
            leases.enter_context(device_lease(identity))
        stack.enter_context(journal_scope(initialize_device_state(workspace, identity)))
        yield app


def _create_app(settings, *, serial=None, debug_images='on_failure', trace=None):
    app, _address, _adb_path = _build_app(
        settings, serial=serial, debug_images=debug_images, trace=trace,
    )
    return app


def _build_app(settings, *, serial=None, debug_images='on_failure', trace=None,
               resource_loader=None, connection_loader=None):
    from .failure_images import FailureFrames, create_task_debug
    owned_trace = trace is None
    if owned_trace:
        runs = ROOT / '.maaplus/runs'
        trace = (TaskTraceSession(runs, emit=lambda **entry: None) if debug_images == 'on_failure'
                 else TraceSession(runs))
    try:
        Toolkit.init_option(str(ROOT / '.maaplus/native'), {'save_on_error': True})
        controller, address, adb_path = (connection_loader or connect_device)(settings, serial=serial)
        settings = resolve_package(settings, address, adb_path)
        debug = create_task_debug(trace, debug_images)
        observe = debug.observe if isinstance(debug, FailureFrames) else None
        tasker = Tasker()
        resource = (resource_loader or load_resource)()
        navigator, interaction = create_navigator(settings), create_interaction()
        if not tasker.bind(resource, controller) or getattr(tasker, 'inited', True) is False:
            raise RuntimeError('无法将资源和模拟器绑定到 MaaFramework')
        compact = isinstance(debug, FailureFrames) and isinstance(trace, TaskTraceSession) and not trace.verbose
        runtime_type = TaskRuntime if compact else LiveRuntime
        runtime = runtime_type(tasker=tasker, controller=controller, resource=resource,
                               interaction=interaction, debug=debug, trace=trace)
        if compact:
            observe = runtime.observe_frame
        app = NavigationApp.from_runtime(runtime, navigator=navigator, trace=trace)
        check_resolution = partial(resolution_guard, observe=observe) if observe is not None else resolution_guard
        app.guard('截图尺寸', check_resolution, priority=2000, max_consecutive=1)
        register_guards(app, settings)
        return app, address, adb_path
    except BaseException:
        if owned_trace:
            trace.close()
        raise
