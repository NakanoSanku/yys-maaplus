"""Injectable ADB emulator discovery and alias grouping."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Callable, Iterable
from ..bootstrap import resolve_device_identity
from .device_input import DeviceInput, INPUT_HEIGHT, INPUT_WIDTH, InputPoint, TapInput
from .models import DeviceConfig, DiscoveredAliasGroup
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
    try:
        import winreg
    except ImportError:
        return None

    key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\MuMuPlayer'
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, access=winreg.KEY_READ | view) as installed:
                location, _ = winreg.QueryValueEx(installed, 'InstallLocation')
        except OSError:
            continue
        if not isinstance(location, str) or not (root := Path(location.strip().strip('"'))).is_absolute():
            continue
        for directory in ('nx_main', 'shell', ''):
            manager = root / directory / 'MuMuManager.exe'
            if manager.is_file():
                return manager
    return None


def _command_output(run, command: list[str], *, timeout: int) -> str:
    try:
        proc = run(command, capture_output=True, text=True, encoding='utf-8', errors='replace',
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


def adb_idle_capture(device: DeviceConfig, workspace_dir: Path, *, runner=subprocess.run) -> bytes:
    if not device.serial:
        raise RuntimeError('设备没有配置 ADB 地址')
    adb = validate_adb_path(device.adb_path or 'adb', workspace_dir)
    try:
        result = runner([adb, '-s', device.serial, 'exec-out', 'screencap', '-p'],
                        capture_output=True, timeout=CAPTURE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('ADB 截图超时') from error
    except OSError as error:
        raise RuntimeError(f'无法运行 adb：{error}') from error
    if result.returncode != 0:
        message = (result.stderr or b'').decode('utf-8', 'replace').strip()
        raise RuntimeError(f'ADB 截图失败：{message or result.returncode}')
    png = bytes(result.stdout or b'')
    if not png.startswith(PNG_SIGNATURE):
        raise RuntimeError('ADB 截图返回的不是 PNG 数据')
    return png


def adb_idle_input(device: DeviceConfig, workspace_dir: Path, gesture: DeviceInput, *, runner=subprocess.run) -> None:
    """Send input to the default display while the caller holds the device lease."""
    if not device.serial:
        raise RuntimeError('设备没有配置 ADB 地址')
    adb = validate_adb_path(device.adb_path or 'adb', workspace_dir)

    def shell(*args: str) -> str:
        try:
            result = runner([adb, '-s', device.serial, 'shell', *args], capture_output=True,
                            text=True, encoding='utf-8', errors='replace', timeout=10)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError('ADB 手动操作超时') from error
        except OSError as error:
            raise RuntimeError(f'无法运行 adb：{error}') from error
        if result.returncode != 0:
            raise RuntimeError(f'ADB 手动操作失败：{result.stderr.strip() or result.returncode}')
        return result.stdout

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

    def scale(point: InputPoint) -> tuple[str, str]:
        x, y = point
        return str(x * width // INPUT_WIDTH), str(y * height // INPUT_HEIGHT)

    if isinstance(gesture, TapInput):
        shell('input', 'tap', *scale(gesture.point))
    else:
        shell('input', 'swipe', *scale(gesture.points[0]), *scale(gesture.points[-1]), str(gesture.duration_ms))
