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
import tempfile
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from functools import partial
from pathlib import Path
from .adb import (adb_key, serial_key, release_controller, AdbError, BoundedAdbController as AdbController, adb, check_and_repair_display,
                  run_transport, run_command, wait_job)
from . import emulators
from maa.define import MaaAdbInputMethodEnum, MaaAdbScreencapMethodEnum
from maa.resource import Resource
from maa.tasker import Tasker
from maa.toolkit import Toolkit
from maaplus import ClickConfig, GuardResult, InteractionConfig, point, SwipeConfig, timing
from maaplus.dev import TraceSession
from .guards import register_guards
from .login_channels import GAME_PACKAGE as _GAME_PACKAGE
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


def create_interaction(humanizer=None):
    if humanizer is not None:
        from .humanization import interaction_for
        return interaction_for(humanizer)
    return InteractionConfig(
        click=ClickConfig(resolver=point.random(padding=.15), duration=timing.random(40, 90),
                          pre_delay=timing.random(50, 100), post_delay=timing.random(200, 400)),
        swipe=SwipeConfig(interpolation=human_path(), duration=timing.random(400, 650),
                          post_delay=timing.random(250, 450)),
        action_interval=timing.random(60, 120))


# ── 启动 ────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parents[1]
from .assets import resource_directory
RESOURCE = resource_directory()


def _load_bundle(path, ep=None):
    resource = Resource()
    if ep is not None:
        select = {'auto': resource.use_auto_ep, 'cpu': resource.use_cpu,
                  'directml': resource.use_directml}[ep]
        if not select():
            if not resource.use_cpu():
                raise RuntimeError('无法初始化 OCR 推理后端')
            ep = 'cpu'
    resource.inference_backend = ep or 'auto'
    if not resource.post_bundle(str(path)).wait().succeeded:
        raise RuntimeError(f'资源加载失败: {path}')
    resource.color_templates = register(resource, path / 'image')
    return resource


def load_resource(path=RESOURCE):
    from .ocr_engine import engine_request, prewarm
    engine = engine_request.get()
    try:
        resource = _load_bundle(path, engine.inference_ep if engine else None)
    except RuntimeError:
        if engine is None or engine.inference_ep == 'cpu':
            raise
        resource = _load_bundle(path, 'cpu')
    if engine is not None:
        resource = prewarm(resource, engine, lambda: _load_bundle(path, 'cpu'))
    return resource


class QueueResourceCache:
    """Hold a reference to the current immutable bundle for this queue."""

    def __init__(self, path=None):
        from .resource_pool import shared_bundle
        self._bundle = shared_bundle(path if path is not None else RESOURCE)

    def clear(self):
        with self._bundle.lock:
            self._bundle.resource = None

    def __call__(self):
        from .resource_pool import shared_bundle
        from .ocr_engine import engine_request
        engine = engine_request.get()
        if engine is not None:
            self._bundle = shared_bundle(self._bundle.path, engine.inference_ep)
        return self._bundle.get(load_resource)



def resolution_guard(tick, *, observe=None, telemetry=None):
    digest = observe(tick.image, tick.context.task_name) if observe is not None else None
    if tick.image.shape[:2] != (720, 1280):
        raise ValueError(f'资源需要 1280x720 横屏截图，当前 {tick.image.shape}')
    if telemetry:
        from .persistence import active_state_root
        if (active_state_root() is not None and tick.context.task_name != '切换账号'
                and not getattr(tick.runtime, 'account_verification_pending', False) and not tick.state.get('recovered_to_home')):
            telemetry(tick)
    if isinstance(trace := getattr(tick.runtime, 'trace', None), TaskTraceSession):
        trace.observe_frame(tick.image, tick.context.task_name, digest=digest)
    return GuardResult.IGNORE


def discover_device():
    devices = Toolkit.find_adb_devices()
    if len(devices) != 1:
        addresses = ', '.join(device.address for device in devices) or '(none)'
        raise RuntimeError(
            f'需要 --serial 或 device.serial；发现地址: {addresses}。'
            '多个地址可能是同一个模拟器的别名（例如 emulator-5554 与 127.0.0.1:端口），'
            '不能据此认定是多个独立设备。'
        )
    return devices[0]


def connect_device(settings, *, serial=None, discovered=None, repair_transport=True):
    """Connect only the leased address and activate vendor capture for verified instances."""
    address = serial or settings.device.serial
    requested_adb = settings.device.adb_path
    adb_path = shutil.which(requested_adb) or requested_adb
    extra = None
    methods = MaaAdbScreencapMethodEnum.Default
    inputs = MaaAdbInputMethodEnum.Default
    if address:
        match = emulators.match_address(address, include_stopped=settings.device.auto_start_emulator)
        if match:
            adapter, instance = match
            if requested_adb == 'adb':
                adb_path = str(adapter.adb_path() or adb_path)
            if settings.device.auto_start_emulator and not instance.running:
                adapter.launch(instance.index)
                emulators.wait_for_boot(adb_path, address)
                match = emulators.match_address(address)
            if match and match[1].running:
                extra = match[0].extras(match[1])
                methods |= MaaAdbScreencapMethodEnum.EmulatorExtras
    else:
        device = discovered or discover_device()
        address, adb_path = device.address, device.adb_path
        extra, methods, inputs = device.config, device.screencap_methods, device.input_methods

    def build(config, capture_methods):
        options = {'config': config} if config else {}
        controller = AdbController(adb_path=adb_path, address=address, screencap_methods=capture_methods,
                                   input_methods=inputs, **options)
        def connect():
            if not wait_job(controller.post_connection()).succeeded:
                raise RuntimeError(f'连接失败: {address} (adb={adb_path})；请检查地址和 adb 路径')
        try:
            if repair_transport and getattr(controller, 'transport', None):
                run_transport(connect, adb_path, address)
            else:
                connect()
            if config and not wait_job(controller.post_screencap()).succeeded:
                raise RuntimeError(f'{address} 模拟器高速截图失败')
        except Exception:
            release_controller(controller)
            raise
        return controller

    fallback = (MaaAdbScreencapMethodEnum.MinicapDirect | MaaAdbScreencapMethodEnum.RawByNetcat
                | MaaAdbScreencapMethodEnum.Encode)

    def software_capture():
        replacement = build(None, fallback)
        if not replacement.set_screenshot_target_long_side(1280):
            release_controller(replacement)
            raise RuntimeError('软件截图后端未接受目标尺寸')
        return replacement

    try:
        controller = build(extra, methods)
        if extra:
            controller.software_capture = software_capture
    except RuntimeError:
        if not extra:
            raise
        controller = build(None, fallback)
    try:
        check_and_repair_display(adb_path, address, repair=settings.device.auto_repair_display)
        if not controller.set_screenshot_target_long_side(1280):
            raise RuntimeError('设置截图长边 1280 失败')
    except Exception:
        release_controller(controller)
        raise
    return controller, address, adb_path


class QueueConnectionCache:
    """Reuse a verified controller for the lifetime of one device lease."""

    def __init__(self):
        self._connection = None
        self._requested = None
        self._lock = threading.RLock()

    def clear(self):
        with self._lock:
            if self._connection is not None:
                release_controller(self._connection[0])
            self._connection = self._requested = None

    def replaced(self, previous, replacement):
        with self._lock:
            if self._connection is not None and self._connection[0] is previous:
                self._connection = (replacement, *self._connection[1:])

    def __call__(self, settings, *, serial=None):
        address = serial_key(serial or settings.device.serial)
        requested = settings.device.adb_path
        with self._lock:
            connection = self._connection
            if connection is not None and address == serial_key(connection[1]):
                same_adb = (requested == self._requested or adb_key(requested) == adb_key(connection[2]))
                if same_adb:
                    controller = connection[0]
                    try:
                        alive = controller.connected and wait_job(controller.post_screencap()).succeeded
                    except RuntimeError:
                        alive = False
                    if alive:
                        return connection
            self.clear()
            connection = connect_device(settings, serial=serial)
            if address and not callable(getattr(connection[0], 'close', None)):
                self._connection, self._requested = connection, requested
            return connection


def foreground_package(address, adb_path):
    output = adb([str(adb_path), '-s', address, 'shell', 'dumpsys', 'activity', 'top'])
    resumed = [line for line in output.splitlines() if 'ResumedActivity' in line]
    activity = resumed or [line for line in output.splitlines() if line.strip().startswith('ACTIVITY ')]
    if activity and (found := re.search(r'\b(com\.[\w.]+)/', activity[-1])):
        return found[1]
    return ''


def resolve_package(settings, address, adb_path):
    from .login_channels import configured_channel, package_channel

    configured = settings.device.package
    channel = configured_channel(settings.device.channel, settings.account_switch.channel)
    if configured and channel != 'auto' and package_channel(configured) != channel:
        raise ValueError('配置的阴阳师包名与设备或账号渠道不一致')

    def allowed(package):
        found = package_channel(package)
        return (found != 'auto' and (not configured or configured == package)
                and (channel == 'auto' or found == channel))

    prefix = [str(adb_path), '-s', address, 'shell']
    if configured and not settings.guards.auto_login:
        return settings
    foreground = foreground_package(address, adb_path)
    if allowed(foreground):
        return replace(settings, device=replace(settings.device, package=foreground))
    packages = [line.removeprefix('package:') for line in adb([*prefix, 'pm', 'list', 'packages']).splitlines()
                if line.startswith('package:')]
    candidates = [p for p in packages if allowed(p)]
    if not settings.guards.auto_login or len(candidates) != 1:
        raise RuntimeError('无法识别前台阴阳师包名；请打开游戏或设置 device.package')
    package, = candidates
    adb([*prefix, 'monkey', '-p', package, '-c', 'android.intent.category.LAUNCHER', '1'])
    return replace(settings, device=replace(settings.device, package=package))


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
    exec_run = partial(run_command, runner=runner)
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


def lease_directory():
    # Physical device exclusion also spans users' different --config-dir workspaces.
    user_runtime = os.environ.get('LOCALAPPDATA') if os.name == 'nt' else os.environ.get('XDG_RUNTIME_DIR')
    if not user_runtime:
        user_runtime = Path(tempfile.gettempdir()) / f'yys-{getattr(os, "getuid", lambda: "user")()}'
    return Path(user_runtime) / 'yys-maaplus/leases'


def _lease_path(identity=None):
    directory = lease_directory()
    if not identity:
        return directory / 'discovery.lock'
    normalized = str(identity).strip()
    digest = hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:16]
    prefix = re.sub(r'[^A-Za-z0-9._-]+', '_', normalized).strip('_')[:24] or 'device'
    return directory / f'{prefix}-{digest}.lock'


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
            if os.fstat(lease.fileno()).st_size == 0:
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
                try:
                    same_file = os.path.samestat(os.fstat(lease.fileno()), path.stat())
                except FileNotFoundError:
                    same_file = False
                if not same_file:
                    raise DeviceLeaseBusy(f'设备租约已更新{detail}，请重试')
                if os.utime in os.supports_fd:
                    os.utime(lease.fileno(), None)
                else:
                    os.utime(path, None)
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
                _create_app(settings, serial=explicit, debug_images=debug_images, trace=trace, workspace_dir=workspace)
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
        device = discover_device()
        identity = resolve_device_identity(device.address, device.adb_path)
        leases.enter_context(device_lease(identity))
        app, _, _ = _build_app(
            settings, debug_images=debug_images, trace=trace, workspace_dir=workspace,
            connection_loader=lambda config, *, serial: connect_device(config, discovered=device),
        )
        stack.enter_context(app)
        if identity == device.address:
            connected = resolve_device_identity(device.address, device.adb_path)
            if connected != identity:
                leases.enter_context(device_lease(connected))
                identity = connected
        stack.enter_context(journal_scope(initialize_device_state(workspace, identity)))
        yield app


def _create_app(settings, *, serial=None, debug_images='on_failure', trace=None, workspace_dir=None):
    app, _address, _adb_path = _build_app(
        settings, serial=serial, debug_images=debug_images, trace=trace, workspace_dir=workspace_dir,
    )
    return app


def _build_app(settings, *, serial=None, debug_images='on_failure', trace=None,
               resource_loader=None, connection_loader=None, workspace_dir=None):
    from .failure_images import FailureFrames, create_task_debug
    workspace = Path(workspace_dir or Path.cwd()).resolve()
    owned_trace = trace is None
    if owned_trace:
        runs = workspace / '.maaplus/runs'
        trace = TaskTraceSession(runs, emit=lambda **entry: None,
                                 verbose=debug_images not in ('off', 'on_failure'))
    try:
        Toolkit.init_option(str(workspace / '.maaplus/native'), {'save_on_error': False})
        from .ocr_engine import load_in_background
        resource_job = load_in_background(resource_loader or load_resource, settings.engine)
        controller, address, adb_path = (connection_loader or connect_device)(settings, serial=serial)
        settings = resolve_package(settings, address, adb_path)
        if isinstance(trace, TaskTraceSession):
            trace.failure_image_format = settings.engine.failure_image_format
            trace.archive_developer_log = debug_images not in ('off', 'on_failure')
        debug = create_task_debug(trace, debug_images)
        observe = debug.observe if isinstance(debug, FailureFrames) else None
        tasker = Tasker()
        resource = resource_job.result()
        from .humanization import create_humanizer
        humanizer = create_humanizer(settings, session_key=serial_key(address))
        navigator, interaction = create_navigator(settings), create_interaction(humanizer)
        if not tasker.bind(resource, controller) or getattr(tasker, 'inited', True) is False:
            raise RuntimeError('无法将资源和模拟器绑定到 MaaFramework')
        compact = isinstance(debug, FailureFrames) and isinstance(trace, TaskTraceSession) and not trace.verbose
        runtime_type = TaskRuntime if compact else LiveRuntime
        runtime = runtime_type(tasker=tasker, controller=controller, resource=resource,
                               interaction=interaction, debug=debug, trace=trace)
        runtime.connection_replaced = getattr(connection_loader, 'replaced', None)
        runtime.humanizer = humanizer
        runtime.game_package = settings.device.package
        runtime.ocr_threads = settings.engine.ocr_threads
        runtime.active_buffs = set() if settings.guards.close_buffs_on_abort else None
        if compact:
            observe = runtime.observe_frame
        app = NavigationApp.from_runtime(runtime, navigator=navigator, trace=trace)
        app.workspace_dir = workspace
        from .telemetry import ResourceObserver
        check_resolution = partial(resolution_guard, observe=observe, telemetry=ResourceObserver())
        app.guard('截图尺寸', check_resolution, priority=2000, max_consecutive=1)
        register_guards(app, settings)
        return app, address, adb_path
    except BaseException:
        if owned_trace:
            trace.close()
        raise
