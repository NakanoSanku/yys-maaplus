"""Injectable ADB emulator discovery and alias grouping."""
from __future__ import annotations

from dataclasses import dataclass
import shutil
import subprocess
from typing import Callable, Iterable

from ..bootstrap import resolve_device_identity
from .models import DiscoveredAliasGroup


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
