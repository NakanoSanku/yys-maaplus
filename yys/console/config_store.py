"""TOML config loading, validation, .bak backup, safety diff, and safe-mode prep."""

from __future__ import annotations

import os
import sys
import uuid
from dataclasses import asdict, fields, is_dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from ..diagnostics import validate_live_settings
from ..settings import Settings
from ..tasks import (
    BattleSpec, NON_BATTLE_ONCE_KEYS, TASK_CHALLENGE_OPTIONS, TEAM_PRESET_KEYS,
    task_run_settings, validate_task_run, validate_task_times,
)
from .models import TaskRunParameters


TaskFormDefaults = dict[str, dict[str, str | int | bool | tuple[str, ...]]]


# ── 任务配置 ────────────────────────────────────────────────────
# CLI-equivalent task validation and live-check validation.

def prepare_task_settings(
    settings: Settings,
    spec: BattleSpec,
    times: int | None,
    *,
    device_serial: str = '',
    safe_mode: bool = False,
    options: dict[str, Any] | None = None,
) -> tuple[Settings, dict[str, dict[str, Any]] | None]:
    """Validate and adjust settings for a task run, applying --live-check rules when safe_mode."""
    if safe_mode and spec.key == 'digui' and times is None:
        times = settings.digui.times
    validate_task_times(spec.key, times)
    effective, overrides = task_run_settings(settings, spec.key, times, options=options)
    validate_task_run(effective, spec.key, times)
    if safe_mode:
        # The queue permits device defaults. CLI --live-check still requires an explicit --times.
        validation_times = times if times is not None else getattr(getattr(effective, spec.key), 'times', 1)
        validate_live_settings(effective, spec, validation_times)
        if device_serial and device_serial != settings.device.serial:
            raise ValueError('safe_mode (live-check) forbids overriding the safe profile device address')

    return effective, overrides


# ── 配置读写 ────────────────────────────────────────────────────

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from ..bootstrap import ROOT
from ..settings import load as load_settings, parse_toml
from .paths import config_path
from .safety import active_safety_warnings, detect_safety_warnings, approve_config


def resolve_config_path(config_file: str, base_dir: Path) -> Path:
    return config_path(config_file, base_dir)


def settings_to_dict(settings: Settings) -> dict[str, Any]:
    raw: dict[str, Any] = {}
    for item in fields(settings):
        if item.name in ('explicit_keys', 'custom'):
            continue
        value = getattr(settings, item.name)
        if is_dataclass(value):
            raw[item.name] = _convert_tuples(asdict(value))
    return raw


def _convert_tuples(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _convert_tuples(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_convert_tuples(v) for v in value]
    if isinstance(value, list):
        return [_convert_tuples(v) for v in value]
    return value


def _format_toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, str):
        escaped = (
            value.replace('\\', '\\\\')
            .replace('"', '\\"')
            .replace('\n', '\\n')
            .replace('\r', '\\r')
            .replace('\t', '\\t')
        )
        return f'"{escaped}"'
    if isinstance(value, (list, tuple)):
        inner = ', '.join(_format_toml_value(item) for item in value)
        return f'[{inner}]'
    raise ValueError(f'Unsupported TOML value type: {type(value).__name__}')


def _write_toml_table(lines: list[str], prefix: str, table: dict[str, Any]) -> None:
    scalars: list[tuple[str, Any]] = []
    subtables: list[tuple[str, dict[str, Any]]] = []
    for key, val in table.items():
        if val is None:
            continue
        if isinstance(val, dict):
            subtables.append((key, val))
        else:
            scalars.append((key, val))
    if prefix and (scalars or not subtables):
        lines.append(f'[{prefix}]')
    for key, val in scalars:
        lines.append(f'{key} = {_format_toml_value(val)}')
    if prefix and scalars:
        lines.append('')
    for key, sub in subtables:
        child_prefix = f'{prefix}.{key}' if prefix else key
        _write_toml_table(lines, child_prefix, sub)


def dump_toml(data: dict[str, Any]) -> str:
    lines: list[str] = []
    _write_toml_table(lines, '', data)
    return '\n'.join(lines).rstrip() + '\n'


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, val in patch.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], val)
        else:
            merged[key] = val
    return merged


def validate_toml_text(raw_toml: str, target_path: Path) -> Settings:
    return parse_toml(raw_toml, source=target_path)


def task_form_values(task, config):
    fields = TASK_CHALLENGE_OPTIONS.get(task, {})
    condition_keys = set()
    for field in fields.values():
        if condition := field.get('visible_when'):
            condition_keys.update(clause['field'] for clause in condition.get('all_of', (condition,)))
    options = {key: getattr(config, key) for key in sorted(fields.keys() | condition_keys)}
    if task == 'team':
        options.update(role=config.role, create_room=config.create_room)
    if task in TEAM_PRESET_KEYS:
        options['team_preset'] = config.preset if config.preset_enabled else False
    return options


@lru_cache(maxsize=16)
def task_form_defaults(raw_toml: str, target_path: Path) -> TaskFormDefaults:
    """Project task options and their display conditions from a validated configuration."""
    settings = validate_toml_text(raw_toml, target_path)
    defaults = {task: task_form_values(task, getattr(settings, task))
                for task in sorted(TASK_CHALLENGE_OPTIONS.keys() | TEAM_PRESET_KEYS)}
    shop = settings.weekly_shop
    # Editing an older queue entry can override this device's scope or products separately.
    defaults['weekly_shop'].update(shelf=shop.shelf, pages=shop.pages, products=shop.products)
    return defaults


def record_task_parameters(task, config, times=None) -> TaskRunParameters | None:
    """Capture the task form fields from the approved settings for this attempt."""
    options = task_form_values(task, config)
    if task == 'barrier_card':
        options['card_types'] = list(config.card_types)
    count = None if task in NON_BATTLE_ONCE_KEYS else times if times is not None else getattr(config, 'times', None)
    if not options and count is None:
        return None
    return {'times': count, 'options': _convert_tuples(options)}


def read_config_view(config_path: Path, *, fallback_dir: Path | None = None) -> dict[str, Any]:
    exists = config_path.is_file()
    raw_toml = ''
    validation_error = ''
    parsed_settings = Settings()

    if exists:
        raw_toml = config_path.read_text(encoding='utf-8-sig')
        try:
            parsed_settings = load_settings(config_path)
        except Exception as exc:
            validation_error = str(exc)
    else:
        search_root = fallback_dir or ROOT
        example_path = search_root / 'config.example.toml'
        if not example_path.is_file():
            example_path = ROOT / 'config.example.toml'
        if example_path.is_file():
            raw_toml = example_path.read_text(encoding='utf-8')
            try:
                parsed_settings = validate_toml_text(raw_toml, config_path)
            except Exception as exc:
                validation_error = str(exc)
        else:
            raw_toml = dump_toml(settings_to_dict(parsed_settings))

    return {
        'path': str(config_path),
        'exists': exists,
        'raw_toml': raw_toml,
        'settings': settings_to_dict(parsed_settings),
        'validation_error': validation_error,
        'has_backup': config_path.with_name(config_path.name + '.bak').is_file(),
    }


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f'.{path.name}.{uuid.uuid4().hex[:8]}.tmp')
    tmp_path.write_text(text, encoding='utf-8')
    os.replace(tmp_path, path)


def _save_validated_toml(
    config_path: Path,
    raw_toml: str,
    *,
    confirmed: bool = False,
) -> dict[str, Any]:
    raw_toml = raw_toml.removeprefix('\ufeff')
    new_settings = validate_toml_text(raw_toml, config_path)
    warnings = active_safety_warnings(new_settings)
    if warnings and confirmed is not True:
        return {
            'saved': False,
            'requires_confirmation': True,
            'warnings': warnings,
            'path': str(config_path),
            'backup_path': '',
        }
    backup_path_str = ''
    if config_path.is_file():
        backup_path = config_path.with_name(config_path.name + '.bak')
        _atomic_write_text(backup_path, config_path.read_text(encoding='utf-8'))
        backup_path_str = str(backup_path)
    _atomic_write_text(config_path, raw_toml)
    if confirmed is True:
        approve_config(config_path, raw_toml)
    return {
        'saved': True,
        'requires_confirmation': False,
        'warnings': warnings,
        'path': str(config_path),
        'backup_path': backup_path_str,
        'raw_toml': raw_toml,
        'settings': settings_to_dict(new_settings),
    }


def save_raw_toml(config_path: Path, raw_toml: str, *, confirmed: bool = False) -> dict[str, Any]:
    return _save_validated_toml(config_path, raw_toml, confirmed=confirmed)


def save_form_patch(
    config_path: Path,
    patch: dict[str, Any],
    *,
    confirmed: bool = False,
    fallback_dir: Path | None = None,
) -> dict[str, Any]:
    view = read_config_view(config_path, fallback_dir=fallback_dir)
    base_raw = view['raw_toml']
    parsed_table: dict[str, Any] = {}
    if base_raw.strip():
        try:
            parsed_table = tomllib.loads(base_raw)
        except Exception:
            parsed_table = settings_to_dict(Settings())
    merged_table = _deep_merge(parsed_table, patch)
    rendered = dump_toml(merged_table)
    return _save_validated_toml(config_path, rendered, confirmed=confirmed)


def create_config_from_example(
    target_path: Path,
    *,
    fallback_dir: Path | None = None,
) -> dict[str, Any]:
    """Create target_path from config.example.toml via exclusive open; never overwrites."""
    if target_path.exists() or target_path.is_symlink():
        view = (
            read_config_view(target_path, fallback_dir=fallback_dir)
            if target_path.is_file() and not target_path.is_symlink()
            else {'raw_toml': '', 'settings': settings_to_dict(Settings()), 'warnings': []}
        )
        return {
            'created': False,
            'already_exists': True,
            'path': str(target_path),
            'raw_toml': view.get('raw_toml', ''),
            'settings': view.get('settings', {}),
            'warnings': view.get('warnings', []),
        }

    search_root = fallback_dir or ROOT
    example_path = search_root / 'config.example.toml'
    if not example_path.is_file():
        example_path = ROOT / 'config.example.toml'
    if not example_path.is_file():
        raise FileNotFoundError(f'Template config not found: {example_path}')

    example_text = example_path.read_text(encoding='utf-8')
    target_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target_path.open('xb') as handle:
            handle.write(example_text.encode('utf-8'))
    except FileExistsError:
        view = (
            read_config_view(target_path, fallback_dir=fallback_dir)
            if target_path.is_file() and not target_path.is_symlink()
            else {'raw_toml': '', 'settings': settings_to_dict(Settings()), 'warnings': []}
        )
        return {
            'created': False,
            'already_exists': True,
            'path': str(target_path),
            'raw_toml': view.get('raw_toml', ''),
            'settings': view.get('settings', {}),
            'warnings': view.get('warnings', []),
        }

    view = read_config_view(target_path, fallback_dir=fallback_dir)
    return {
        'created': True,
        'already_exists': False,
        'path': str(target_path),
        'raw_toml': view.get('raw_toml', example_text),
        'settings': view.get('settings', {}),
        'warnings': view.get('warnings', []),
    }
