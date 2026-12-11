"""Locally configured, already signed-in game accounts on a single emulator."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re


def account_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,47}', value):
        raise ValueError('账号 ID 仅可使用小写英数、横线和下划线')
    if value in {'con', 'prn', 'aux', 'nul'} or re.fullmatch(r'(?:com|lpt)[0-9]', value):
        raise ValueError('账号 ID 是系统保留名')
    return value


@dataclass(frozen=True)
class AccountConfig:
    id: str
    name: str
    channel: str
    login_id: str
    server: str
    role: str
    config_file: str = 'config.toml'
    daily_runtime_limit_minutes: int = 0

    @classmethod
    def parse(cls, key, raw):
        if not isinstance(raw, dict) or key != raw.get('id', key):
            raise ValueError('账号资料无效')
        values = {}
        for field in ('name', 'channel', 'login_id', 'server', 'role', 'config_file'):
            value = raw.get(field, key if field == 'name' else 'config.toml' if field == 'config_file' else '')
            if not isinstance(value, str) or not value.strip() or len(value) > 150 or any(ord(c) < 32 for c in value):
                raise ValueError(f'请填写有效的账号资料 {field}')
            values[field] = value.strip()
        return cls(account_id(key), **values, daily_runtime_limit_minutes=runtime_limit(raw.get('daily_runtime_limit_minutes', 0)))


def runtime_limit(value):
    if type(value) is not int or not 0 <= value <= 1440:
        raise ValueError('每日运行上限须为 0 到 1440 分钟，0 表示关闭')
    return value


def parse_accounts(raw, workspace=None):
    if not isinstance(raw, dict) or len(raw) > 100:
        raise ValueError('设备账号应为按 ID 分组的对象')
    profiles = {key: AccountConfig.parse(key, value) for key, value in raw.items()}
    if len({(p.server, p.role) for p in profiles.values()}) != len(profiles):
        raise ValueError('同一设备的区服和角色组合必须唯一')
    if workspace is not None:
        from .console.paths import config_path
        for profile in profiles.values():
            config_path(profile.config_file, Path(workspace))
    return profiles

def verify_account_binding(root, profile, *, record=False):
    """Keep an account ID's journals attached to the same signed-in character across edits and restarts."""
    from .persistence import Journal
    identity = (profile.channel, profile.login_id, profile.server, profile.role)
    fingerprint = sha256(json.dumps(identity, ensure_ascii=False).encode('utf8')).hexdigest()
    journal = Journal('account_binding', root)
    previous = journal.read()
    if previous and previous.get('identity') != fingerprint:
        raise ValueError(f'账号 ID {profile.id} 已有其他角色的记录，请为新角色使用单独的账号 ID')
    if record and not previous:
        journal.write({'identity': fingerprint})
