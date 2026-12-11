"""Configurable console UI defaults, validation, and persistence (.maaplus/console/ui.json)."""

from __future__ import annotations

from copy import deepcopy
import logging
from pathlib import Path
from typing import Any

from yys.tasks import ALL_TASKS

from .models import read_json, write_json
from ..tasks import NON_BATTLE_ONCE_KEYS

logger = logging.getLogger(__name__)

MAX_QUICK_ACTIONS = 24
MAX_LABEL_LENGTH = 40
MAX_COPY_LENGTH = 500

ALL_TASK_BY_KEY = {spec.key: spec for spec in ALL_TASKS}

DEFAULT_ACTION_LABELS: dict[str, str] = {}

DEFAULT_UI_CONFIG: dict[str, Any] = {
    'guide_enabled': True,
    'tips_enabled': True,
    'quick_actions': [
        {'task_key': 'exploration', 'label': '探索', 'default_count': 1},
        {'task_key': 'personal', 'label': '个人突破', 'default_count': 1},
        {'task_key': 'foster', 'label': '寄养', 'default_count': 1},
        {'task_key': 'awakening', 'label': '单人觉醒', 'default_count': 1},
        {'task_key': 'liudao', 'label': '六道椒图', 'default_count': 1},
    ],
    'guide_try_task': {'task_key': 'mail', 'label': ALL_TASK_BY_KEY['mail'].name, 'default_count': 1},
    'guide_try_secondary': {'task_key': 'awakening', 'label': '单人觉醒', 'default_count': 1},
    'guide_steps': [],
    'tips': [],
}

_ALLOWED_TOP_KEYS = frozenset(DEFAULT_UI_CONFIG.keys())
_ALLOWED_ACTION_KEYS = frozenset({'task_key', 'label', 'default_count'})
_ALLOWED_GUIDE_STEP_KEYS = frozenset({'id', 'title', 'description'})
_ALLOWED_TIP_KEYS = frozenset({'id', 'title', 'body'})


def ui_config_path(workspace_dir: Path) -> Path:
    """Return the workspace path where console UI configuration is persisted."""
    return Path(workspace_dir) / '.maaplus/console/ui.json'


def default_ui_config() -> dict[str, Any]:
    """Return a deep copy of the built-in default UI configuration."""
    return deepcopy(DEFAULT_UI_CONFIG)


def _require_bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f'{field} must be a boolean')
    return value


def _require_non_empty_str(value: Any, field: str, *, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f'{field} must be a string')
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f'{field} must not be empty')
    if len(cleaned) > max_length:
        raise ValueError(f'{field} exceeds maximum length of {max_length}')
    return cleaned


def _validate_quick_action(raw: Any, field: str) -> dict[str, Any]:
    if isinstance(raw, dict) and 'preset_id' in raw:
        if set(raw) - {'preset_id', 'label'}:
            raise ValueError('方案快捷操作仅支持方案编号和名称')
        return {'preset_id': _require_non_empty_str(raw['preset_id'], '方案编号', max_length=128),
                'label': _require_non_empty_str(raw.get('label'), '快捷名称', max_length=MAX_LABEL_LENGTH)}
    return _validate_task_action(raw, field)


def _validate_task_action(raw: Any, field: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f'{field} must be an object')
    unknown = set(raw.keys()) - _ALLOWED_ACTION_KEYS
    if unknown:
        raise ValueError(f'{field} contains unknown keys: {sorted(unknown)}')

    task_key_raw = raw.get('task_key')
    if not isinstance(task_key_raw, str) or not task_key_raw.strip():
        raise ValueError(f'{field}.task_key must be a non-empty string')
    task_key = task_key_raw.strip()
    spec = ALL_TASK_BY_KEY.get(task_key)
    if spec is None:
        raise ValueError(f'Unknown task key in {field}: {task_key}')

    if 'default_count' not in raw:
        default_count = 1
    else:
        count_raw = raw['default_count']
        if isinstance(count_raw, bool) or not isinstance(count_raw, int):
            raise ValueError(f'{field}.default_count must be an integer')
        if count_raw < 1:
            raise ValueError(f'{field}.default_count must be a positive integer')
        default_count = count_raw

    if task_key in NON_BATTLE_ONCE_KEYS and default_count != 1:
        raise ValueError(f'{field}.default_count must be 1 for routine task {task_key}')

    if 'label' in raw and raw['label'] is not None:
        label = _require_non_empty_str(raw['label'], f'{field}.label', max_length=MAX_LABEL_LENGTH)
    else:
        label = DEFAULT_ACTION_LABELS.get(task_key, spec.name)

    return {
        'task_key': task_key,
        'label': label,
        'default_count': default_count,
    }


def _validate_override_list(
    raw: Any,
    field: str,
    allowed_keys: frozenset[str],
    optional_text_fields: tuple[str, ...],
) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        raise ValueError(f'{field} must be a list')
    result: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(raw):
        item_field = f'{field}[{idx}]'
        if not isinstance(entry, dict):
            raise ValueError(f'{item_field} must be an object')
        unknown = set(entry.keys()) - allowed_keys
        if unknown:
            raise ValueError(f'{item_field} contains unknown keys: {sorted(unknown)}')
        entry_id = _require_non_empty_str(entry.get('id'), f'{item_field}.id', max_length=MAX_LABEL_LENGTH)
        if entry_id in seen_ids:
            raise ValueError(f'{field} contains duplicate id: {entry_id}')
        seen_ids.add(entry_id)
        normalized: dict[str, str] = {'id': entry_id}
        for key in optional_text_fields:
            if key in entry and entry[key] is not None:
                normalized[key] = _require_non_empty_str(
                    entry[key], f'{item_field}.{key}', max_length=MAX_COPY_LENGTH
                )
        result.append(normalized)
    return result


def validate_and_normalize_ui_config(payload: Any) -> dict[str, Any]:
    """Validate incoming UI config payload and return a canonical normalized copy."""
    if not isinstance(payload, dict):
        raise ValueError('UI config must be a JSON object')

    unknown = set(payload.keys()) - _ALLOWED_TOP_KEYS
    if unknown:
        raise ValueError(f'Unknown UI config keys: {sorted(unknown)}')

    defaults = default_ui_config()

    guide_enabled = (
        _require_bool(payload['guide_enabled'], 'guide_enabled')
        if 'guide_enabled' in payload
        else defaults['guide_enabled']
    )
    tips_enabled = (
        _require_bool(payload['tips_enabled'], 'tips_enabled')
        if 'tips_enabled' in payload
        else defaults['tips_enabled']
    )

    if 'quick_actions' in payload:
        raw_actions = payload['quick_actions']
        if not isinstance(raw_actions, list):
            raise ValueError('quick_actions must be a list')
        if len(raw_actions) > MAX_QUICK_ACTIONS:
            raise ValueError(f'quick_actions may contain at most {MAX_QUICK_ACTIONS} items')
        quick_actions = [
            _validate_quick_action(item, f'quick_actions[{idx}]')
            for idx, item in enumerate(raw_actions)
        ]
    else:
        quick_actions = defaults['quick_actions']

    guide_try_task = (
        _validate_task_action(payload['guide_try_task'], 'guide_try_task')
        if 'guide_try_task' in payload
        else defaults['guide_try_task']
    )

    if 'guide_try_secondary' in payload:
        sec_raw = payload['guide_try_secondary']
        guide_try_secondary = (
            None if sec_raw is None else _validate_task_action(sec_raw, 'guide_try_secondary')
        )
    else:
        guide_try_secondary = defaults['guide_try_secondary']

    guide_steps = (
        _validate_override_list(
            payload['guide_steps'],
            'guide_steps',
            _ALLOWED_GUIDE_STEP_KEYS,
            ('title', 'description'),
        )
        if 'guide_steps' in payload
        else defaults['guide_steps']
    )

    tips = (
        _validate_override_list(
            payload['tips'],
            'tips',
            _ALLOWED_TIP_KEYS,
            ('title', 'body'),
        )
        if 'tips' in payload
        else defaults['tips']
    )

    return {
        'guide_enabled': guide_enabled,
        'tips_enabled': tips_enabled,
        'quick_actions': quick_actions,
        'guide_try_task': guide_try_task,
        'guide_try_secondary': guide_try_secondary,
        'guide_steps': guide_steps,
        'tips': tips,
    }


def load_ui_config(workspace_dir: Path) -> dict[str, Any]:
    """Load persisted UI config from disk, falling back cleanly to defaults."""
    path = ui_config_path(workspace_dir)
    if not path.exists():
        return default_ui_config()
    try:
        raw = read_json(path, None)
        if raw is None:
            return default_ui_config()
        return validate_and_normalize_ui_config(raw)
    except Exception as exc:
        logger.warning('Failed to load UI config from %s, using defaults: %s', path, exc)
        return default_ui_config()


def save_ui_config(workspace_dir: Path, payload: Any) -> dict[str, Any]:
    """Validate and atomically persist UI config to .maaplus/console/ui.json."""
    normalized = validate_and_normalize_ui_config(payload)
    write_json(ui_config_path(workspace_dir), normalized)
    return normalized
