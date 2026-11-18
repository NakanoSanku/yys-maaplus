"""Injectable ADB emulator discovery and alias grouping."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable
from ..bootstrap import resolve_device_identity
from .models import DeviceConfig, DiscoveredAliasGroup
from .paths import validate_adb_path


# ── 设备发现 ────────────────────────────────────────────────────

@dataclass(frozen=True)
class RawAdbCandidate:
    address: str
    adb_path: str = 'adb'
    model: str = ''


def parse_adb_devices_output(output: str, *, adb_path: str = 'adb') -> list[RawAdbCandidate]:
    """Parse stdout from `adb devices -l` into connected device candidates."""
    candidates: list[RawAdbCandidate] = []
    for raw_line in str(output or '').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('List of devices') or line.startswith('*'):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        address = parts[0].strip()
        state = parts[1].strip().lower()
        if state != 'device' or not address:
            continue
        model = ''
        for token in parts[2:]:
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


def discover_devices(
    *,
    adb_path: str = 'adb',
    toolkit_finder: Callable[[], Iterable[object]] | None = None,
    runner: Callable[..., object] | None = None,
    include_toolkit: bool | None = None,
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

    exec_run = runner or subprocess.run
    try:
        proc = exec_run(
            [resolved_adb, 'devices', '-l'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=8,
        )
        if getattr(proc, 'returncode', 0) == 0:
            for item in parse_adb_devices_output(getattr(proc, 'stdout', ''), adb_path=resolved_adb):
                existing = raw_items.get(item.address)
                if existing is None:
                    raw_items[item.address] = item
                elif not existing.model and item.model:
                    raw_items[item.address] = RawAdbCandidate(
                        address=existing.address, adb_path=existing.adb_path, model=item.model,
                    )
    except (OSError, subprocess.SubprocessError):
        pass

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
