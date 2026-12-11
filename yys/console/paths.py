"""Filesystem and executable boundaries for the local console API."""

import re
from pathlib import Path

from ..paths import within_project


def config_path(value: str, root: Path) -> Path:
    path = within_project(root / (value or 'config.toml'), root)
    if path.suffix.lower() != '.toml' or ':' in path.name:
        raise ValueError('Config file must be a TOML file')
    return path


def validate_adb_path(value: str, root: Path) -> str:
    # The installed PATH adb is trusted; HTTP clients cannot select other programs.
    if value == 'adb':
        return value
    candidate = Path(value)
    if candidate.is_absolute() and candidate.name.lower() == 'adb.exe' and candidate.is_file():
        from ..emulators import installed_adbs
        if candidate.resolve() in installed_adbs():
            return str(candidate.resolve())
    path = within_project(root / value, root)
    if path.name.lower() not in ('adb', 'adb.exe'):
        raise ValueError('adb_path must select adb or a project-local adb.exe')
    return str(path)


def validate_device_id(value: str) -> str:
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', value):
        raise ValueError('Invalid device ID')
    return value
