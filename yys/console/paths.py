"""Filesystem and executable boundaries for the local console API."""

import hashlib
import re
from pathlib import Path, PureWindowsPath


# ── 路径校验 ────────────────────────────────────────────────────

def _comparison_path(path):
    # Windows realpath may retain the extended prefix when a missing ancestor
    # appears during resolution. Compare equivalent DOS/UNC names consistently;
    # keep the resolved path itself (and its symlink resolution) for filesystem IO.
    if isinstance(path, PureWindowsPath):
        value = str(path)
        if value.upper().startswith('\\\\?\\UNC\\'):
            return PureWindowsPath('\\\\' + value[8:])
        if re.match(r'^\\\\\?\\[A-Za-z]:\\', value):
            return PureWindowsPath(value[4:])
    return path


def within_project(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    resolved_root = root.resolve()
    if not _comparison_path(resolved).is_relative_to(_comparison_path(resolved_root)):
        raise ValueError('Path escapes project directory')
    return resolved


def config_path(value: str, root: Path) -> Path:
    path = within_project(root / (value or 'config.toml'), root)
    if path.suffix.lower() != '.toml' or ':' in path.name:
        raise ValueError('Config file must be a TOML file')
    return path


def validate_adb_path(value: str, root: Path) -> str:
    # The installed PATH adb is trusted; HTTP clients cannot select other programs.
    if value == 'adb':
        return value
    path = within_project(root / value, root)
    if path.name.lower() not in ('adb', 'adb.exe'):
        raise ValueError('adb_path must select adb or a project-local adb.exe')
    return str(path)


def validate_device_id(value: str) -> str:
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', value):
        raise ValueError('Invalid device ID')
    return value


# ── 设备状态目录 ────────────────────────────────────────────────
# Per-emulator persistent journals; preserve the existing foster timer for migration.

def device_state_root(workspace: Path, identity: str) -> Path:
    key = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:24]
    return within_project(workspace / '.maaplus/state/devices' / key, workspace)


def initialize_device_state(workspace: Path, identity: str) -> Path:
    from .models import read_json, write_json
    root = device_state_root(workspace, identity)
    marker = root / '.initialized'
    if not marker.exists():
        root.mkdir(parents=True, exist_ok=True)
        for name in ('daily', 'purchases', 'foster', 'personal'):
            source = within_project(workspace / '.maaplus/state' / f'{name}.json', workspace)
            target = root / f'{name}.json'
            if source.is_file() and not target.exists():
                write_json(target, read_json(source, {}))
        marker.write_text('1', encoding='utf-8')
    return root
