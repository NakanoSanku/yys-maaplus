"""Locally authorized emulator maintenance and account scheduling overview."""
from collections import OrderedDict
from contextlib import ExitStack
from datetime import datetime, timedelta
from threading import Lock
from time import perf_counter

from .. import adb, emulators
from ..bootstrap import DeviceLeaseBusy, device_lease
from .paths import validate_adb_path

_cpu_samples = OrderedDict()
_cpu_lock = Lock()
ACCOUNT_SWITCH_WINDOW = timedelta(minutes=5)


def matrix(service):
    devices = service.list_devices()
    reminders = []
    rows = []
    for dev in devices:
        accounts = dev.get('accounts') or {'': {'name': '设备默认账号'}}
        active = (dev['worker'].get('current_item') or {}).get('account_id') or dev.get('current_account_id')
        for key, profile in accounts.items():
            rows.append({'device_id': dev['id'], 'device': dev['name'], 'account_id': key, 'account': profile['name'],
                         'server': profile.get('server', ''), 'role': profile.get('role', ''), 'current': key == active,
                         'state': dev['worker'].get('state', 'idle')})
    for rule in service.list_schedules()['rules']:
        if rule.get('enabled') and rule.get('next_run_at'):
            reminders.append({key: rule.get(key) for key in ('id', 'name', 'device_id', 'account_id', 'target_key', 'next_run_at', 'cut_in')})
    slots = {}
    for row in reminders:
        row['conflict'] = False
        moment = datetime.fromisoformat(row['next_run_at']).timestamp()
        slots.setdefault(row['device_id'], []).append((moment, row))
    for group in slots.values():
        group.sort(key=lambda entry: entry[0])
        for i, (moment, row) in enumerate(group):
            for following, other in group[i + 1:]:
                if following - moment > ACCOUNT_SWITCH_WINDOW.total_seconds():
                    break
                if row['account_id'] != other['account_id']:
                    row['conflict'] = other['conflict'] = True
    return {'accounts': rows, 'calendar': sorted(reminders, key=lambda r:r['next_run_at'])}


def instance_for(vendor, index):
    matches = [(adapter, row) for adapter, row in emulators.inventory() if row.vendor == vendor and row.index == index]
    if len(matches) != 1:
        raise ValueError('找不到唯一匹配的本机模拟器')
    return matches[0]


def repair_instance_display(service, vendor, index):
    from ..bootstrap import resolve_device_identity
    adapter, row = instance_for(vendor, index)
    if not row.running or not row.address:
        raise ValueError('请先启动模拟器')
    with service._lifecycle_lock:
        path = str(adapter.adb_path() or 'adb')
        identity = resolve_device_identity(row.address, path, runner=service._discovery_runner)
        with device_lease(identity):
            adb.check_and_repair_display(path, row.address, repair=True, runner=service._discovery_runner)
    return {'ok': True}


def control(service, vendor, index, action):
    adapter, row = instance_for(vendor, index)
    if action == 'hide':
        from ..window_manager import show_instance
        show_instance(adapter, row, visible=False)
    else:
        with service._lifecycle_lock, ExitStack() as locks:
            identities = set()
            for dev in service.list_devices():
                match = emulators.match_address(dev['serial'], include_stopped=True)
                if match and (match[1].vendor, match[1].index) == (vendor, index):
                    ident = service._ensure_device(dev['id']).identity
                    if not ident:
                        raise ValueError('模拟器尚未取得稳定设备标识')
                    identities.add(ident)
            for ident in sorted(identities):
                locks.enter_context(device_lease(ident))
            (adapter.shutdown if action == 'stop' else adapter.restart)(index)
    return {'accepted': True, 'instance': row.view()}


def repair(service, device_id, action):
    with service._lifecycle_lock:
        dev = service._ensure_device(device_id)
        if not dev.identity:
            raise ValueError('模拟器尚未取得稳定设备标识')
        path = validate_adb_path(dev.adb_path, service.workspace_dir)
        with device_lease(dev.identity):
            if action == 'display':
                adb.check_and_repair_display(path, dev.serial, repair=True, runner=service._discovery_runner)
            elif not adb.repair_transport(path, dev.serial, offline=True, runner=service._discovery_runner):
                raise ValueError('ADB 未恢复，请检查模拟器连接')
    return {'ok': True}


def process_usage(pid):
    import os
    if not pid or os.name != 'nt':
        return None, None
    from ctypes import Structure, WinDLL, byref, c_size_t, c_ulonglong, sizeof
    from ctypes.wintypes import BOOL, DWORD, HANDLE, LPVOID
    class Memory(Structure):
        _fields_ = [('size', DWORD), ('faults', DWORD), ('peak', c_size_t), ('working', c_size_t),
                    ('pool_peak', c_size_t), ('pool', c_size_t), ('nonpaged_peak', c_size_t),
                    ('nonpaged', c_size_t), ('pagefile', c_size_t), ('pagefile_peak', c_size_t)]
    kernel = WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [DWORD, BOOL, DWORD]
    kernel.OpenProcess.restype = HANDLE
    kernel.CloseHandle.argtypes = [HANDLE]
    kernel.GetProcessTimes.argtypes = [HANDLE, LPVOID, LPVOID, LPVOID, LPVOID]
    handle = kernel.OpenProcess(0x0400 | 0x0010, False, pid)
    if not handle:
        return None, None
    try:
        memory = Memory(size=sizeof(Memory))
        psapi = WinDLL('psapi')
        psapi.GetProcessMemoryInfo.argtypes = [HANDLE, LPVOID, DWORD]
        working = memory.working if psapi.GetProcessMemoryInfo(handle, byref(memory), memory.size) else None
        percent = None
        times = [c_ulonglong() for _ in range(4)]
        if kernel.GetProcessTimes(handle, *(byref(t) for t in times)):
            key = (pid, times[0].value)
            seconds = (times[2].value + times[3].value) / 10_000_000
            with _cpu_lock:
                now = perf_counter()
                previous = _cpu_samples.pop(key, None)
                if previous is not None and now - previous[0] < 0.1:
                    _cpu_samples[key] = previous
                else:
                    _cpu_samples[key] = now, seconds
                    if previous is not None and seconds >= previous[1]:
                        percent = round((seconds - previous[1]) * 100 / (now - previous[0]) / (os.cpu_count() or 1), 1)
                while len(_cpu_samples) > 128:
                    _cpu_samples.popitem(last=False)
        return percent, working
    finally:
        kernel.CloseHandle(handle)


def diagnose(service, device_id):
    from ..health_monitor import rendering_health

    device = service._ensure_device(device_id)
    path = validate_adb_path(device.adb_path, service.workspace_dir)
    match = emulators.match_address(device.serial, include_stopped=True)
    adapter, instance = match if match else (None, None)
    pid = instance.pid if instance else 0
    cpu, memory = process_usage(pid)
    latency = None
    display = {'healthy': False, 'detail': '尚未取得稳定设备标识'}
    try:
        if device.identity:
            with device_lease(device.identity):
                start = perf_counter()
                try:
                    state = adb.adb([path, '-s', device.serial, 'get-state'], runner=service._discovery_runner, timeout=4)
                    if state == 'device':
                        latency = round((perf_counter() - start) * 1000, 2)
                except (OSError, RuntimeError):
                    pass
                try:
                    adb.check_and_repair_display(path, device.serial, runner=service._discovery_runner)
                    display = {'healthy': True, 'detail': '1280 × 720 · 240 dpi'}
                except (OSError, ValueError, RuntimeError) as exc:
                    display = {'healthy': False, 'detail': str(exc)}
    except DeviceLeaseBusy:
        display = {'healthy': False, 'detail': '设备正在运行，空闲时可检查显示'}
    graphics = adapter.graphics(instance.index) if adapter else {'engine': None, 'fps_limit': None, 'memory_mib': None}
    clock = getattr(service, '_clock', None)
    rendering = rendering_health(service.workspace_dir, device_id, now=clock() if clock is not None else None,
                                 vendor=adapter.vendor if adapter else '', engine=graphics['engine'])
    return {'pid': pid or None, 'cpu_percent': cpu, 'memory_bytes': memory, 'ipc_latency_ms': latency,
            'extras': list(adapter.extras(instance).get('extras', {})) if adapter and instance.running else [],
            'display': display, 'graphics': graphics, 'rendering': rendering}
