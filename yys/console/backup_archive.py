"""Portable backup manifest, bounded ZIP IO, and export serialization."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from io import BytesIO
import json
from pathlib import Path
import re
from stat import S_IFMT, S_IFREG
from struct import Struct
from typing import Any
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as ZipDataError

from .. import backup_crypto
from ..notifications import PushConfig
from ..paths import within_project
from ..persistence import device_state_root
from .models import DeviceConfig, QueuePreset, ScheduleRule, now_dt
from .paths import config_path, validate_adb_path, validate_device_id
from .scheduler import is_countdown_rule


FORMAT_VERSION = 1
MAX_ENTRIES = 2000
MAX_EXPANDED_BYTES = 20 * 1024 * 1024
MAX_UPLOAD_BYTES = MAX_EXPANDED_BYTES + 1024 * 1024
MAX_JSON_UPLOAD_BYTES = 4 * ((MAX_UPLOAD_BYTES + 2) // 3) + 4096
FILES = {
    'devices': 'devices.json', 'presets': 'presets.json', 'schedules': 'schedules.json',
    'ui': 'ui-config.json', 'notifications': 'notifications.json',
}
STATE_FILE = 'account-state.json'
STATE_JOURNALS = ('skin_profile', 'daily_metrics')
MAX_STATE_BYTES = 1024 * 1024
CATEGORIES = (*FILES, 'task_configs', 'account_state')
LABELS = dict(zip(CATEGORIES, ('模拟器', '队列预设与组合方案', '定时计划', '界面配置', '消息推送',
                             '任务配置', '皮肤校准与资源日报')))
MANIFEST = 'manifest.json'
TASK_CONFIG_NAME = re.compile(r'task_configs/([A-Za-z0-9_-]{1,80})(?:/accounts/([a-z0-9][a-z0-9_-]{0,47}))?\.toml')
DEVICE_FIELDS = ('id', 'name', 'serial', 'adb_path', 'config_file', 'enabled', 'safe_mode', 'queue_loop', 'accounts',
                 'daily_runtime_limit_minutes')
PRESET_ITEM_FIELDS = ('task', 'times', 'options', 'account_id', 'only_if', 'stamina_cost')
SCHEDULE_FIELDS = ('id', 'name', 'device_id', 'kind', 'time_hhmm', 'weekdays', 'interval_minutes', 'run_at',
                   'target_type', 'target_key', 'account_id', 'times', 'options', 'auto_start', 'enabled', 'retry_limit',
                   'retry_delay_minutes', 'cut_in', 'timezone', 'active_start', 'active_end',
                   'priority', 'window_end_hhmm', 'deadline_minutes', 'drain_minutes', 'jitter_minutes')
SECRETS = {'token', 'uid', 'url', 'headers', 'signing_secret', 'channels'}
WEBHOOK_FIELDS = {'method', 'content_type', 'body_template'}
END_OF_DIRECTORY = Struct('<4s4H2LH')


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + '\n'


def _read_json(content: bytes) -> Any:
    def object_from_pairs(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('JSON 包含重复字段')
        return result

    def reject_constant(_value):
        raise ValueError('JSON 包含无效数值')

    return json.loads(content.decode('utf-8'), object_pairs_hook=object_from_pairs, parse_constant=reject_constant)


def _fields(raw: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    return {name: raw[name] for name in names if name in raw}


def make_export(
    workspace: Path, *, devices: dict[str, DeviceConfig], presets: dict[str, QueuePreset],
    schedules: dict[str, ScheduleRule], ui: dict[str, Any], push: PushConfig, include_secrets: bool,
    include_state: bool = False,
) -> dict[str, bytes]:
    rows = []
    task_configs = {}
    size = 0
    for device in devices.values():
        validate_device_id(device.id)
        values = _fields(device.to_dict(), DEVICE_FIELDS)
        if not device.daily_runtime_limit_minutes:
            values.pop('daily_runtime_limit_minutes', None)
        adb_path = validate_adb_path(device.adb_path, workspace)
        if adb_path != 'adb':
            values['adb_path'] = (Path(adb_path).relative_to(workspace).as_posix()
                                  if Path(adb_path).is_relative_to(workspace) else 'adb')
        bindings = {'': (values, device.config_file)}
        bindings.update({key: (values['accounts'][key], profile.config_file)
                         for key, profile in device.accounts.items()})
        for key, (record, config_file) in bindings.items():
            path = config_path(config_file, workspace)
            record['config_file'] = path.relative_to(workspace).as_posix()
            if not path.is_file():
                continue
            with path.open('rb') as config:
                raw = config.read(MAX_EXPANDED_BYTES - size + 1)
            size += len(raw)
            if size > MAX_EXPANDED_BYTES or len(task_configs) >= MAX_ENTRIES:
                raise ValueError('配置超出备份限制（20 MB 或 2000 个文件）')
            member = f'{device.id}/accounts/{key}' if key else device.id
            task_configs[f'task_configs/{member}.toml'] = raw
        if not device.accounts:
            values.pop('accounts')
            values.pop('config_file')
        rows.append(values)

    push_values = push.storage_values()
    if not include_secrets:
        push_values = {key: value for key, value in push_values.items() if key not in SECRETS}
    payloads = {
        'devices': rows,
        'presets': [{**preset.to_dict(), 'items': [_fields(item, PRESET_ITEM_FIELDS)
                                                  for item in preset.items]} for preset in presets.values()],
        'schedules': [_fields(rule.to_dict(persisted=True), SCHEDULE_FIELDS) for rule in schedules.values()
                      if not is_countdown_rule(rule)],
        'ui': ui,
        'notifications': push_values,
    }
    files = {**{FILES[key]: json_text(value).encode('utf-8') for key, value in payloads.items()}, **task_configs}
    if include_state:
        files[STATE_FILE] = json_text(_export_account_state(workspace, devices)).encode('utf-8')
    return files


def _binding(device, key):
    if key:
        profile = device.accounts[key]
        parts = (profile.channel, profile.login_id, profile.server, profile.role)
    else:
        parts = (device.serial,)
    return sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def _export_account_state(workspace, devices):
    records = []
    total = 0
    for device in devices.values():
        if not device.identity:
            continue
        for account in device.accounts or ('',):
            root = device_state_root(workspace, device.identity, account)
            journals = {}
            for name in STATE_JOURNALS:
                path = within_project(root / (name + '.json'), root)
                if path.is_file():
                    with path.open('rb') as source:
                        raw = source.read(MAX_STATE_BYTES + 1)
                    total += len(raw)
                    if len(raw) > MAX_STATE_BYTES or total > MAX_EXPANDED_BYTES:
                        raise ValueError('单份校准或日报文件超出备份大小限制')
                    journals[name] = _validated_account_state(_read_json(raw), name)
            if journals:
                records.append({'device': device.id, 'account': account, 'binding': _binding(device, account),
                                'journals': journals})
    return records


def _validated_account_state(data, name):
    from ..config_migrations import schema_version

    if not isinstance(data, dict):
        raise ValueError('校准或日报文件格式无效')
    schema_version(data)
    if name == 'skin_profile':
        from ..ui.skin_calibration import LABELS

        if not isinstance(data.get('labels'), dict) or data['labels'].keys() - set(LABELS):
            raise ValueError('皮肤校准内容无效')
        from base64 import b64decode
        from PIL import Image

        for label in data['labels'].values():
            required = {'box', 'png'}
            if not isinstance(label, dict) or not required <= label.keys() <= required | {'threshold'}:
                raise ValueError('皮肤校准框格式无效')
            threshold = label.get('threshold', .94)
            if type(threshold) not in (int, float) or not .70 <= threshold <= 1:
                raise ValueError('皮肤校准阈值无效')
            box = label['box']
            if (not isinstance(box, list) or len(box) != 4 or any(type(n) is not int for n in box)
                    or min(box[:2]) < 0 or min(box[2:]) < 1 or box[0] + box[2] > 1280 or box[1] + box[3] > 720):
                raise ValueError('皮肤校准框超出画面')
            if not isinstance(label['png'], str) or len(label['png']) > MAX_STATE_BYTES:
                raise ValueError('皮肤图样超出备份限制')
            try:
                with Image.open(BytesIO(b64decode(label['png'], validate=True)), formats=('PNG',)) as png:
                    if png.size != tuple(box[2:]):
                        raise ValueError('皮肤图样与校准框尺寸不符')
                    png.verify()
            except (OSError, Image.DecompressionBombError):
                raise ValueError('皮肤图样格式无效') from None
    return data


def pack_export(files: dict[str, bytes], *, include_secrets: bool, password: str = '') -> tuple[bytes, str]:
    if (include_secrets or STATE_FILE in files) and not password:
        raise ValueError('含推送密钥或账号状态的备份需要加密口令')
    now = now_dt()
    manifest = {
        'format_version': FORMAT_VERSION,
        'exported_at': now.isoformat(timespec='seconds'),
        'secrets_included': include_secrets,
        'files': {name: sha256(data).hexdigest() for name, data in files.items()},
    }
    try:
        manifest['app_version'] = version('yys-maaplus')
    except PackageNotFoundError:
        pass
    content = json_text(manifest).encode('utf-8')
    if len(files) + 1 > MAX_ENTRIES or sum(map(len, files.values())) + len(content) > MAX_EXPANDED_BYTES:
        raise ValueError('配置超出备份限制（20 MB 或 2000 个文件）')
    output = BytesIO()
    with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, content)
        for name, value in files.items():
            archive.writestr(name, value)
    name = f'yys-maaplus-backup-{now:%Y%m%d-%H%M%S}'
    if password:
        return backup_crypto.encrypt(output.getvalue(), password), name + '.yysbak'
    return output.getvalue(), name + '.zip'


@dataclass(frozen=True)
class BackupArchive:
    files: dict[str, bytes]
    secrets_included: bool


def _check_directory(content: bytes) -> None:
    # Bound the central directory before ZipFile materializes its entries. Version 1 never needs ZIP64.
    end = content.rfind(b'PK\x05\x06', max(0, len(content) - 65557))
    if end < 0 or len(content) - end < END_OF_DIRECTORY.size:
        raise ValueError('无法读取备份 ZIP')
    _, disk, start_disk, disk_count, count, size, _, comment_size = END_OF_DIRECTORY.unpack_from(content, end)
    if count > MAX_ENTRIES or size > 1024 * 1024:
        raise ValueError(f'备份 ZIP 的文件数或目录大小超出限制（最多 {MAX_ENTRIES} 个文件）')
    if (disk or start_disk or disk_count != count or end + END_OF_DIRECTORY.size + comment_size != len(content)
            or (end >= 20 and content[end - 20:end - 16] == b'PK\x06\x07')):
        raise ValueError('不支持此备份 ZIP 格式')


def read_archive(content: bytes, *, password: str = '') -> BackupArchive:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError('备份文件超出上传大小限制')
    encrypted = content.startswith(backup_crypto.MAGIC)
    if encrypted:
        content = backup_crypto.decrypt(content, password)
    _check_directory(content)
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ENTRIES:
                raise ValueError(f'备份 ZIP 最多包含 {MAX_ENTRIES} 个文件')
            if sum(entry.file_size for entry in entries) > MAX_EXPANDED_BYTES:
                raise ValueError('备份 ZIP 解压后不得超过 20 MB')
            names = set()
            for entry in entries:
                name = entry.orig_filename
                if '..' in name or name.startswith('/') or ':' in name or '\\' in name or '\0' in name:
                    raise ValueError('备份 ZIP 包含不安全的文件路径')
                if (name not in (MANIFEST, *FILES.values()) and not TASK_CONFIG_NAME.fullmatch(name)
                        and not (encrypted and name == STATE_FILE)):
                    raise ValueError('备份 ZIP 包含未知文件')
                if (name in names or S_IFMT(entry.external_attr >> 16) not in (0, S_IFREG)
                        or entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                    raise ValueError('备份 ZIP 包含重复或不支持的文件条目')
                names.add(name)
            if MANIFEST not in names:
                raise ValueError('备份 ZIP 缺少 manifest.json')
            manifest_info = archive.getinfo(MANIFEST)
            with archive.open(manifest_info) as member:
                manifest_bytes = member.read(min(MAX_EXPANDED_BYTES, manifest_info.file_size) + 1)
            if len(manifest_bytes) != manifest_info.file_size or len(manifest_bytes) > MAX_EXPANDED_BYTES:
                raise ValueError('备份 ZIP 的解压大小与文件清单不一致')
            manifest = _parse_manifest(manifest_bytes)
            if manifest['files'].keys() != names - {MANIFEST}:
                raise ValueError('备份 ZIP 内容与 manifest.json 文件清单不一致')
            files = {}
            remaining = MAX_EXPANDED_BYTES - len(manifest_bytes)
            for entry in entries:
                if entry.filename == MANIFEST:
                    continue
                with archive.open(entry) as member:
                    data = member.read(min(remaining, entry.file_size) + 1)
                if len(data) != entry.file_size or len(data) > remaining:
                    raise ValueError('备份 ZIP 的解压大小与文件清单不一致')
                remaining -= len(data)
                if sha256(data).hexdigest() != manifest['files'][entry.filename]:
                    raise ValueError(f'备份文件 SHA-256 校验不符：{entry.filename}')
                files[entry.filename] = data
    except (BadZipFile, NotImplementedError, RuntimeError, EOFError, ZipDataError, UnicodeDecodeError):
        raise ValueError('无法读取备份 ZIP，文件可能已损坏') from None
    return BackupArchive(files, manifest['secrets_included'])


def _parse_manifest(content: bytes) -> dict[str, Any]:
    try:
        manifest = _read_json(content)
    except (ValueError, RecursionError):
        raise ValueError('备份 manifest.json 格式有误') from None
    if not isinstance(manifest, dict) or type(manifest.get('format_version')) is not int:
        raise ValueError('备份缺少有效的格式版本号')
    if manifest['format_version'] < FORMAT_VERSION:
        raise ValueError('此备份格式版本过旧，当前控制台不支持')
    if manifest['format_version'] > FORMAT_VERSION:
        raise ValueError('此备份格式版本高于当前支持的版本，请升级控制台')
    files = manifest.get('files')
    if (type(manifest.get('secrets_included')) is not bool or not isinstance(files, dict)
            or not isinstance(manifest.get('exported_at'), str)
            or any(not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest) for digest in files.values())):
        raise ValueError('备份 manifest.json 的文件清单或元数据无效')
    return manifest
