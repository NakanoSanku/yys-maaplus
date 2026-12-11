"""Versioned, deterministic migrations for user-authored TOML profiles."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path


SCHEMA_VERSION = 1

# These names refer to the v0 schema only. A later schema can reuse a retired name.
_REMOVED = {'daily', 'scroll', 'signin', 'courtyard_bonus', 'golden', 'event_phase2', 'illustration'}
_MODE = {'sougenbi', 'personal', 'guild', 'share', 'mail', 'weekly_shop', 'foster',
         'barrier_card', 'team', 'hyakki', 'lbs', 'agency', 'bond', 'shop', 'dojo', 'monthly'}
_ATTACK_CAP = {'personal', 'guild', 'team', 'digui', 'secret', 'hero_experience', 'hero_skill',
               'qiling', 'duel', 'investigation', 'hyakki', 'ultra', 'dojo', 'lbs', 'monthly'}
_RETIRED = {
    'mode': _MODE,
    'max_attacks': _ATTACK_CAP,
    'max_entries': {'exploration'},
    'max_battles': {'exploration', 'bounty'},
    'max_searches': {'qiling'},
    'read_only': {'shop', 'weekly_shop', 'foster'},
    'one_click': {'agency'},
    'inspection_exit': {'bond', 'dojo'},
    'blessing': {'bond'},
    'end_location': {'shop'},
    'genji_boss': {'monthly'},
}


@dataclass(frozen=True)
class MigrationReport:
    source_version: int
    target_version: int
    removed: tuple[str, ...] = ()


def schema_version(data: dict) -> int:
    version = data.get('schema_version', 0)
    if type(version) is not int or not 0 <= version <= SCHEMA_VERSION:
        raise ValueError(f'不支持的 schema_version {version!r}，当前支持 0 至 {SCHEMA_VERSION}')
    return version


def migrate_config_dict(data: dict) -> tuple[dict, MigrationReport]:
    version = schema_version(data)
    result = deepcopy(data)
    removed = []
    if version == 0:
        for section, values in data.items():
            if section in _REMOVED:
                del result[section]
                removed.append(section)
                continue
            if not isinstance(values, dict):
                continue
            for key, value in values.items():
                if (section in _RETIRED.get(key, ())
                        or (section, key, value) == ('qiling', 'target_policy', 'inspect')):
                    del result[section][key]
                    removed.append(f'{section}.{key}')
        result['schema_version'] = SCHEMA_VERSION
    return result, MigrationReport(version, SCHEMA_VERSION, tuple(sorted(removed)))


def patch_document(text, patch):
    """Update just the supplied nodes, retaining comments and trivia on all other nodes."""
    import tomlkit
    from collections.abc import MutableMapping

    def apply(table, values):
        for key, value in values.items():
            if value is None:
                continue
            current = table.get(key)
            if isinstance(value, dict):
                nested = current if isinstance(current, MutableMapping) else tomlkit.table()
                apply(nested, value)
                if nested is not current and nested:
                    table[key] = nested
                continue
            native = current.unwrap() if callable(getattr(current, 'unwrap', None)) else current
            if native != value or type(native) is not type(value):
                table[key] = value

    prefix = '\ufeff' if text.startswith('\ufeff') else ''
    doc = tomlkit.parse(text.removeprefix('\ufeff'))
    apply(doc, patch)
    return prefix + _line_endings(doc.as_string(), text)


def _line_endings(rendered, original):
    if '\r\n' in original and original.count('\n') == original.count('\r\n'):
        return rendered.replace('\r\n', '\n').replace('\n', '\r\n')
    return rendered


def migration_preview(path: Path):
    import tomlkit
    from .settings import parse_toml

    text = path.read_bytes().decode('utf-8-sig')
    doc = tomlkit.parse(text)
    _, report = migrate_config_dict(doc.unwrap())
    if report.source_version < report.target_version:
        for item in report.removed:
            section, dot, key = item.partition('.')
            if dot:
                del doc[section][key]
            else:
                del doc[section]
        doc['schema_version'] = report.target_version
    migrated = _line_endings(doc.as_string(), text)
    parse_toml(migrated, source=path)
    return text, migrated, report


def migrate_file(path: Path, *, dry_run: bool) -> MigrationReport:
    from .atomic_io import atomic_copy_file, atomic_write_bytes
    original = path.read_bytes()
    _, migrated, report = migration_preview(path)
    if not dry_run and report.source_version < report.target_version:
        atomic_copy_file(path, path.with_name(path.name + '.bak'))
        lead = b'\xef\xbb\xbf' if original.startswith(b'\xef\xbb\xbf') else b''
        atomic_write_bytes(path, lead + migrated.encode('utf-8'))
    return report
