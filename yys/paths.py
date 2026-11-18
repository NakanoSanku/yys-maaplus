"""Workspace paths shared by the CLI and console."""

import re
from pathlib import Path, PureWindowsPath


def _comparison_path(path):
    # Windows realpath can retain the extended prefix for a missing ancestor.
    if isinstance(path, PureWindowsPath):
        value = str(path)
        if value.upper().startswith('\\\\?\\UNC\\'):
            return PureWindowsPath('\\\\' + value[8:])
        if re.match(r'^\\\\\?\\[A-Za-z]:\\', value):
            return PureWindowsPath(value[4:])
    return path


def within_project(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    if not _comparison_path(resolved).is_relative_to(_comparison_path(root.resolve())):
        raise ValueError('Path escapes project directory')
    return resolved
