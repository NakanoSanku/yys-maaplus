"""Active safety switches and content-bound explicit console approval."""
from dataclasses import fields, is_dataclass
import hashlib
from pathlib import Path
from typing import Any
from ..settings import Settings
from .models import atomic_write_text


RISKY_TRUE_FIELDS = {
    'auto_summon',
    'shop_buy',
    'summon_shop',
    'double_chest',
    'create_room',
    'preset_enabled',
    'intermediate_compass',
    'upgrade_skill',
    'suppress_boost_reminder',
    'share_reward',
    'auto_login',
    'auto_confirm_kicked',
    'restart_on_disconnect',
    'bounty',
    'exploration',
    'digui',
    'enabled',
}


def active_safety_warnings(settings: Settings, task: str | None = None) -> list[dict[str, Any]]:
    """Include inherited defaults: omission is not consent to resource or social actions."""
    sections = None if task is None else {'guards', task}
    warnings = []
    for section in fields(settings):
        if sections is not None and section.name not in sections:
            continue
        value = getattr(settings, section.name)
        if not is_dataclass(value):
            continue
        for field in fields(value):
            if section.name == 'qiling' and field.name == 'auto_summon' and not value.summon_enabled:
                continue
            if section.name == 'lbs' and field.name == 'create_room':
                continue
            current = getattr(value, field.name)
            risky = (
                (field.name in RISKY_TRUE_FIELDS and current is True)
                or (field.name == 'owned_only' and current is False)
                or (field.name == 'invitations' and current != 'refuse')
                or (field.name == 'strategy' and current in ('auto', 'keep', 'drop'))
                or (field.name == 'fodder' and current != 'off')
                or (field.name == 'buffs' and bool(current))
                or (field.name == 'experience_mode' and current == 'fivefold')
                or (field.name == 'search_mode' and current == 'fivefold')
            )
            if risky:
                key = f'{section.name}.{field.name}'
                warnings.append({'key': key, 'label': key, 'old_value': None,
                                 'new_value': current,
                                 'reason': '此配置允许资源消耗、社交或自动设置操作（包括默认值），需要明确确认。'})
    return warnings


def approve_config(path: Path, raw: str) -> None:
    atomic_write_text(path.with_name(path.name + '.console-approval'),
                      hashlib.sha256(raw.encode('utf-8')).hexdigest())


def require_config_approval(path: Path, raw: str, settings: Settings, task: str) -> None:
    warnings = active_safety_warnings(settings, task)
    if not warnings:
        return
    receipt = path.with_name(path.name + '.console-approval')
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    if receipt.is_file() and not receipt.is_symlink() and receipt.read_text(encoding='utf-8') == digest:
        return
    keys = ', '.join(warning['key'] for warning in warnings)
    raise ValueError(f'需要在配置编辑器明确确认并保存后运行 (confirmation required): {keys}')
