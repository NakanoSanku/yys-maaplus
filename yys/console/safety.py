"""Active safety switches and content-bound explicit console approval."""
from dataclasses import fields, is_dataclass
import hashlib
from pathlib import Path
from typing import Any
from ..settings import Settings


def active_safety_warnings(settings: Settings, task: str | None = None) -> list[dict[str, Any]]:
    """Include inherited defaults: omission is not consent to resource or social actions."""
    sections = None if task is None else {'guards', task}
    if task == 'daily':
        sections.update(key for key in settings.daily.order if getattr(settings.daily, key))
    if task == 'scroll':
        sections.update(('exploration', 'personal'))
        if settings.scroll.guild:
            sections.add('guild')
    warnings = []
    for section in fields(settings):
        if sections is not None and section.name not in sections:
            continue
        value = getattr(settings, section.name)
        if not is_dataclass(value):
            continue
        for field in fields(value):
            current = getattr(value, field.name)
            risky = (
                (field.name in RISKY_TRUE_FIELDS and current is True)
                or (field.name in ('read_only', 'owned_only') and current is False)
                or (field.name == 'invitations' and current != 'refuse')
                or (field.name == 'strategy' and current in ('auto', 'keep', 'drop'))
                or (field.name == 'fodder' and current != 'off')
                or (field.name == 'buffs' and bool(current))
            )
            if risky:
                key = f'{section.name}.{field.name}'
                warnings.append({'key': key, 'label': key, 'old_value': None,
                                 'new_value': current,
                                 'reason': '此配置允许资源消耗、社交或自动设置操作（包括默认值），需要明确确认。'})
    return warnings


def approve_config(path: Path, raw: str) -> None:
    from .config_store import _atomic_write_text
    _atomic_write_text(path.with_name(path.name + '.console-approval'),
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

RISKY_TRUE_FIELDS = {
    'one_click',
    'blessing',
    'confirm_enable',
    'auto_summon',
    'shop_buy',
    'summon_shop',
    'double_chest',
    'create_room',
    'invite_friends',
    'auto_invite',
    'accept_invites',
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

SECTION_LABELS = {
    'device': '设备与基础',
    'guards': '守护与弹窗处理',
    'shop': '商店',
    'weekly_shop': '每周商店',
    'foster': '结界寄养',
    'signin': '签到',
    'daily': '每日一键队列',
    'guild': '阴阳寮',
    'agency': '代办与分享',
    'personal': '个人突破',
    'exploration': '探索',
    'golden': '黄金爪活动',
    'event_phase2': '爬塔二阶段',
}


def detect_safety_warnings(old_settings: Settings, new_settings: Settings) -> list[dict[str, Any]]:
    """Detect safety switch relaxations or risky flag activations between configs."""
    warnings: list[dict[str, Any]] = []
    for item in fields(new_settings):
        sec_name = item.name
        if sec_name in ('explicit_keys', 'custom'):
            continue
        new_sec = getattr(new_settings, sec_name)
        old_sec = getattr(old_settings, sec_name, None)
        if not is_dataclass(new_sec):
            continue
        section_label = SECTION_LABELS.get(sec_name, sec_name)
        for sec_field in fields(new_sec):
            fname = sec_field.name
            new_val = getattr(new_sec, fname)
            old_val = getattr(old_sec, fname, None) if is_dataclass(old_sec) else None
            if fname in ('read_only', 'owned_only') and old_val is True and new_val is False:
                warnings.append({
                    'key': f'{sec_name}.{fname}',
                    'label': f'{section_label}.{fname} 安全保护已关闭',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': '将放宽执行或消费限制（如取消只读或允许挑战非拥有式神），请确认配置无误。',
                })
                continue
            if isinstance(new_val, bool) and fname in RISKY_TRUE_FIELDS:
                if old_val is False and new_val is True:
                    warnings.append({
                        'key': f'{sec_name}.{fname}',
                        'label': f'{section_label}.{fname} 已开启',
                        'old_value': old_val,
                        'new_value': new_val,
                        'reason': '该开关会触发资源消耗、房间协作或自动恢复操作。',
                    })
            if sec_name == 'guards' and fname == 'invitations' and old_val == 'refuse' and new_val != 'refuse':
                warnings.append({
                    'key': 'guards.invitations',
                    'label': '组队邀请处理改为非拒绝模式',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': '自动接受或等待邀请会改变当前流程执行路径。',
                })
            if sec_name == 'personal' and fname == 'strategy' and old_val not in ('keep', 'drop') and new_val in ('keep', 'drop'):
                warnings.append({
                    'key': 'personal.strategy',
                    'label': f'个人突破策略设置为 {new_val}',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': '保级/降级策略可能主动退出战斗以维持勋章区间。',
                })
            if sec_name == 'exploration' and fname == 'fodder' and old_val == 'off' and new_val != 'off':
                warnings.append({
                    'key': 'exploration.fodder',
                    'label': '探索狗粮自动轮换已开启',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': '战斗准备阶段会执行式神替换点击。',
                })
            if fname == 'buffs' and not old_val and bool(new_val):
                warnings.append({
                    'key': f'{sec_name}.buffs',
                    'label': f'{section_label} 自动加成开关已配置',
                    'old_value': list(old_val or ()),
                    'new_value': list(new_val),
                    'reason': '将在战斗前自动开启/关闭对应加成。',
                })
    return warnings


