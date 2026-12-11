"""Injectable ADB emulator discovery and alias grouping."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Callable, Iterable
from ..bootstrap import resolve_device_identity
from .device_input import DeviceInput, INPUT_HEIGHT, INPUT_WIDTH, InputPoint, TapInput
from .models import DeviceConfig, DiscoveredAliasGroup
from ..adb import AdbError, adb_result, run_command
from ..emulators import adapters, installed_adbs
from .paths import validate_adb_path


_ADB_RECONNECT_LOCK = Lock()


# ── 设备发现 ────────────────────────────────────────────────────

@dataclass(frozen=True)
class RawAdbCandidate:
    address: str
    adb_path: str = 'adb'
    model: str = ''


def _adb_rows(output: str) -> Iterable[list[str]]:
    for raw_line in str(output or '').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('List of devices') or line.startswith('*'):
            continue
        parts = line.split()
        if len(parts) >= 2:
            yield parts


def parse_adb_devices_output(output: str, *, adb_path: str = 'adb') -> list[RawAdbCandidate]:
    """Parse stdout from `adb devices -l` into connected device candidates."""
    candidates: list[RawAdbCandidate] = []
    for address, state, *details in _adb_rows(output):
        if state.lower() != 'device':
            continue
        model = ''
        for token in details:
            if token.startswith('model:'):
                model = token.split(':', 1)[1].strip()
                break
        candidates.append(RawAdbCandidate(address=address, adb_path=adb_path, model=model))
    return candidates


def _preferred_address(addresses: list[str]) -> str:
    for addr in addresses:
        if ':' in addr and not addr.startswith('emulator-'):
            return addr
    return addresses[0]


def _default_toolkit_find() -> Iterable[object]:
    from maa.toolkit import Toolkit

    return Toolkit.find_adb_devices()


def _find_mumu_manager() -> Path | None:
    return next((a.manager for a in adapters() if a.vendor == 'mumu'), None)


def _command_output(run, command: list[str], *, timeout: int) -> str:
    try:
        proc = run_command(command, runner=run, capture_output=True, text=True, encoding='utf-8', errors='replace',
                   timeout=timeout, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        return ''
    return (getattr(proc, 'stdout', '') or '') if getattr(proc, 'returncode', 0) == 0 else ''


def _running_mumu_players() -> list[dict]:
    manager = _find_mumu_manager()
    if manager is None:
        return []
    output = _command_output(subprocess.run, [str(manager), 'info', '-v', 'all'], timeout=5)
    try:
        players = json.loads(output.lstrip('\ufeff'))
    except ValueError:
        return []
    if not isinstance(players, dict):
        return []
    return [player for player in players.values()
            if isinstance(player, dict) and player.get('is_android_started') is True]


def _find_mumu_adb_addresses() -> set[str]:
    addresses = set()
    for player in _running_mumu_players():
        port = player.get('adb_port')
        if player.get('adb_host_ip') == '127.0.0.1' and type(port) is int and 1 <= port <= 65535:
            addresses.add(f'127.0.0.1:{port}')
    return addresses


def _scan_adb(run, adb_path: str, mumu_addresses: Iterable[str]) -> list[RawAdbCandidate]:
    list_command = [adb_path, 'devices', '-l']
    with _ADB_RECONNECT_LOCK:
        output = _command_output(run, list_command, timeout=8)
        states = {address: state.lower() for address, state, *_ in _adb_rows(output)}
        missing = [address for address in sorted(set(mumu_addresses)) if states.get(address) in (None, 'offline')]
        for address in missing:
            if states.get(address) == 'offline':
                _command_output(run, [adb_path, 'disconnect', address], timeout=3)
            _command_output(run, [adb_path, 'connect', address], timeout=3)
        if missing and (refreshed := _command_output(run, list_command, timeout=8)):
            output = refreshed
    return parse_adb_devices_output(output, adb_path=adb_path)


def discover_devices(
    *,
    adb_path: str = 'adb',
    toolkit_finder: Callable[[], Iterable[object]] | None = None,
    runner: Callable[..., object] | None = None,
    include_toolkit: bool | None = None,
    mumu_finder: Callable[[], Iterable[str]] | None = None,
) -> list[DiscoveredAliasGroup]:
    """Discover connected emulators and group address aliases pointing to the same instance."""
    resolved_adb = shutil.which(adb_path) or adb_path
    if runner is None and adb_path == 'adb' and not shutil.which(adb_path):
        installed = installed_adbs()
        if installed:
            resolved_adb = str(installed[0])
        elif not include_toolkit and toolkit_finder is None:
            raise AdbError('ADB_NOT_FOUND', '未找到 ADB，请安装 platform-tools 或选择已安装的模拟器 ADB')
    use_toolkit = (runner is None) if include_toolkit is None else include_toolkit
    raw_items: dict[str, RawAdbCandidate] = {}

    if use_toolkit:
        finder = toolkit_finder or _default_toolkit_find
        try:
            found = finder()
        except Exception:
            found = ()
        for entry in found or ():
            addr = str(getattr(entry, 'address', '') or '').strip()
            if not addr:
                continue
            cand_adb = str(getattr(entry, 'adb_path', '') or resolved_adb)
            model = str(getattr(entry, 'name', '') or '')
            raw_items.setdefault(addr, RawAdbCandidate(address=addr, adb_path=cand_adb, model=model))

    if (runner is None and resolved_adb == 'adb' and not shutil.which('adb')
            and not raw_items and not installed_adbs()):
        raise AdbError('ADB_NOT_FOUND', '未找到可用的 ADB 或模拟器内置 adb.exe')
    if mumu_finder is None and runner is None:
        mumu_finder = _find_mumu_adb_addresses
    for item in _scan_adb(runner or subprocess.run, resolved_adb, mumu_finder() if mumu_finder else ()):
        existing = raw_items.get(item.address)
        if existing is None:
            raw_items[item.address] = item
        elif not existing.model and item.model:
            raw_items[item.address] = RawAdbCandidate(
                address=existing.address, adb_path=existing.adb_path, model=item.model,
            )

    grouped: dict[str, list[RawAdbCandidate]] = {}
    for item in raw_items.values():
        identity = resolve_device_identity(item.address, item.adb_path, runner=runner) or item.address
        grouped.setdefault(identity, []).append(item)

    results: list[DiscoveredAliasGroup] = []
    for identity, items in grouped.items():
        addresses = sorted(
            {item.address for item in items},
            key=lambda addr: (0 if (':' in addr and not addr.startswith('emulator-')) else 1, addr),
        )
        preferred = _preferred_address(addresses)
        selected_item = next((item for item in items if item.address == preferred), items[0])
        model = next((item.model for item in items if item.model), '')
        results.append(
            DiscoveredAliasGroup(
                identity=identity,
                addresses=addresses,
                adb_path=selected_item.adb_path,
                selected_address=preferred,
                model=model,
            )
        )
    results.sort(key=lambda group: group.selected_address)
    return results


# ── 空闲截图 ────────────────────────────────────────────────────
# Screenshot of an idle device for the console preview.
#
# While a task runs, the worker reuses that task's controller between ticks. With no task there is
# no controller, so the preview takes one ADB screencap under the device lease (the caller holds
# it), which keeps it from overlapping a CLI run or another alias of the same emulator.

PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
CAPTURE_TIMEOUT_SECONDS = 15


def adb_idle_capture(device: DeviceConfig, workspace_dir: Path, *, runner=subprocess.run, local_cli=False) -> bytes:
    if not device.serial:
        raise RuntimeError('设备没有配置 ADB 地址')
    if local_cli and device.adb_path and device.adb_path != 'adb':
        from shutil import which
        candidate = Path(device.adb_path)
        executable = which(str(candidate)) or which(str(workspace_dir / candidate))
        if not executable or Path(executable).name.lower() not in ('adb', 'adb.exe'):
            raise ValueError('adb_path 需要指向可执行的 adb')
        adb = executable
    else:
        adb = validate_adb_path(device.adb_path or 'adb', workspace_dir)
    cache_key = (workspace_dir, getattr(device, 'id', device.serial))
    try:
        png = adb_result([adb, '-s', device.serial, 'exec-out', 'screencap', '-p'], runner=runner,
                         timeout=CAPTURE_TIMEOUT_SECONDS, action='截图', binary=True) or b''
        if not png.startswith(PNG_SIGNATURE):
            raise RuntimeError('ADB 截图返回的不是 PNG 数据')
    except (OSError, RuntimeError):
        with _display_size_lock:
            _display_sizes.pop(cache_key, None)
        raise
    if len(png) >= 24 and png[12:16] == b'IHDR':
        width = int.from_bytes(png[16:20], 'big')
        height = int.from_bytes(png[20:24], 'big')
        with _display_size_lock:
            cached = _display_sizes.get(cache_key)
            if cached and (width > height) != (cached[2][0] > cached[2][1]):
                _display_sizes.pop(cache_key, None)
    return png


_display_sizes: dict[tuple[Path, str], tuple[tuple[str, str, str], float, tuple[int, int]]] = {}
_display_size_lock = Lock()


def _display_size(device: DeviceConfig, workspace: Path, adb: str, shell) -> tuple[int, int]:
    key = (workspace, device.id)
    identity = (device.serial, device.identity, adb)
    with _display_size_lock:
        cached = _display_sizes.get(key)
        if cached and cached[0] == identity and monotonic() < cached[1]:
            return cached[2]
    sizes = {kind: (int(width), int(height)) for kind, width, height in
             re.findall(r'^(Physical|Override) size: *(\d+)x(\d+)\s*$', shell('wm', 'size'), re.MULTILINE)}
    size = sizes.get('Override', sizes.get('Physical'))
    if size is None or min(size) <= 0:
        raise RuntimeError('无法读取设备屏幕尺寸')
    width, height = size

    # wm size reports the base size. The default display's current size supplies its orientation.
    display = re.search(r'^ *Display: mDisplayId=0\b[^\n]*\n[^\n]*\bcur=(\d+)x(\d+)',
                        shell('dumpsys', 'window', 'displays'), re.MULTILINE)
    if display and (width > height) != (int(display[1]) > int(display[2])):
        width, height = height, width

    with _display_size_lock:
        _display_sizes[key] = (identity, monotonic() + 5, (width, height))
    return width, height


def adb_idle_input(device: DeviceConfig, workspace_dir: Path, gesture: DeviceInput, *, runner=subprocess.run) -> None:
    """Send input to the default display while the caller holds the device lease."""
    if not device.serial:
        raise RuntimeError('设备没有配置 ADB 地址')
    adb = validate_adb_path(device.adb_path or 'adb', workspace_dir)

    def shell(*args: str) -> str:
        return adb_result([adb, '-s', device.serial, 'shell', *args], runner=runner,
                          timeout=10, action='手动操作')

    width, height = _display_size(device, workspace_dir, adb, shell)

    def scale(point: InputPoint) -> tuple[str, str]:
        x, y = point
        return str(x * width // INPUT_WIDTH), str(y * height // INPUT_HEIGHT)

    try:
        if isinstance(gesture, TapInput):
            shell('input', 'tap', *scale(gesture.point))
        else:
            shell('input', 'swipe', *scale(gesture.points[0]), *scale(gesture.points[-1]), str(gesture.duration_ms))
    except (OSError, RuntimeError):
        with _display_size_lock:
            _display_sizes.pop((workspace_dir, device.id), None)
        raise
