"""Portable console configuration archives and transactional restore."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from io import BytesIO
import json
import logging
from pathlib import Path
import re
from shutil import copyfile, which
from stat import S_IFMT, S_IFREG
from struct import Struct
from typing import Any, Callable, TypeVar
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as ZipDataError

from ..notifications import PushConfig, PushError, PushNotifications
from ..paths import within_project
from ..tasks import INTERNAL_TASK_KEYS, find_task, validate_task_options, validate_task_times
from .config_store import validate_toml_text
from .models import (DeviceConfig, QueuePreset, ScheduleRule, atomic_copy_file, atomic_write_text,
                     now_dt, validate_schedule_retry_settings)
from .paths import config_path, validate_adb_path, validate_device_id
from .plans import validate_preset_items
from .safety import active_safety_warnings
from .scheduler import ScheduleManager, is_countdown_rule
from .ui_config import ui_config_path, validate_and_normalize_ui_config

FORMAT_VERSION = 1
MAX_ENTRIES = 2000
MAX_EXPANDED_BYTES = 20 * 1024 * 1024
MAX_UPLOAD_BYTES = MAX_EXPANDED_BYTES + 1024 * 1024
MAX_JSON_UPLOAD_BYTES = 4 * ((MAX_UPLOAD_BYTES + 2) // 3) + 4096
MAX_REPORTED_ISSUES = 200
FILES = {
    'devices': 'devices.json', 'presets': 'presets.json', 'schedules': 'schedules.json',
    'ui': 'ui-config.json', 'notifications': 'notifications.json',
}
CATEGORIES = (*FILES, 'task_configs')
LABELS = dict(zip(CATEGORIES, ('模拟器', '队列预设与组合方案', '定时计划', '界面配置', '消息推送', '任务配置')))
MANIFEST = 'manifest.json'
TASK_CONFIG_NAME = re.compile(r'task_configs/([A-Za-z0-9_-]{1,80})\.toml')
DEVICE_FIELDS = ('id', 'name', 'serial', 'adb_path', 'enabled', 'safe_mode', 'queue_loop')
SCHEDULE_FIELDS = ('id', 'name', 'device_id', 'kind', 'time_hhmm', 'weekdays', 'interval_minutes', 'run_at',
                   'target_type', 'target_key', 'times', 'options', 'auto_start', 'enabled', 'retry_limit',
                   'retry_delay_minutes', 'cut_in')
SECRETS = {'token', 'uid', 'url', 'headers'}
WEBHOOK_FIELDS = {'method', 'content_type', 'body_template'}
END_OF_DIRECTORY = Struct('<4s4H2LH')
logger = logging.getLogger(__name__)


class BackupApplyError(RuntimeError):
    """A restore failed during persistence or synchronization."""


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
) -> dict[str, bytes]:
    rows = []
    task_configs = {}
    size = 0
    for device in devices.values():
        validate_device_id(device.id)
        values = _fields(device.to_dict(), DEVICE_FIELDS)
        adb_path = validate_adb_path(device.adb_path, workspace)
        if adb_path != 'adb':
            values['adb_path'] = Path(adb_path).relative_to(workspace).as_posix()
        rows.append(values)
        path = config_path(device.config_file, workspace)
        if path.is_file():
            with path.open('rb') as config:
                raw = config.read(MAX_EXPANDED_BYTES - size + 1)
            size += len(raw)
            if size > MAX_EXPANDED_BYTES or len(task_configs) >= MAX_ENTRIES:
                raise ValueError('配置超出备份限制（20 MB 或 2000 个文件）')
            task_configs[f'task_configs/{device.id}.toml'] = raw.decode('utf-8-sig').replace('\r\n', '\n').encode('utf-8')

    push_values = push.storage_values()
    if not include_secrets:
        push_values = {key: value for key, value in push_values.items() if key not in SECRETS}
    payloads = {
        'devices': rows,
        'presets': [{**preset.to_dict(), 'items': [_fields(item, ('task', 'times', 'options'))
                                                  for item in preset.items]} for preset in presets.values()],
        'schedules': [_fields(rule.to_dict(), SCHEDULE_FIELDS) for rule in schedules.values()
                      if not is_countdown_rule(rule)],
        'ui': ui,
        'notifications': push_values,
    }
    return {**{FILES[key]: json_text(value).encode('utf-8') for key, value in payloads.items()}, **task_configs}


def pack_export(files: dict[str, bytes], *, include_secrets: bool) -> tuple[bytes, str]:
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
    return output.getvalue(), f'yys-maaplus-backup-{now:%Y%m%d-%H%M%S}.zip'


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


def read_archive(content: bytes) -> BackupArchive:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError('备份 ZIP 超出上传大小限制')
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
                if name != MANIFEST and name not in FILES.values() and not TASK_CONFIG_NAME.fullmatch(name):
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


@dataclass
class CategoryChanges:
    present: bool
    selected: bool
    added: int = 0
    overwritten: int = 0
    skipped: int = 0
    removed: int = 0

    def accepted(self, exists: bool) -> None:
        if exists:
            self.overwritten += 1
        else:
            self.added += 1


@dataclass
class ImportPlan:
    mode: str
    categories: dict[str, CategoryChanges]
    secrets_included: bool
    devices: dict[str, DeviceConfig] | None = None
    presets: dict[str, QueuePreset] | None = None
    schedules: dict[str, ScheduleRule] | None = None
    writes: dict[Path, str | None] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    extra_warnings: int = 0
    extra_conflicts: int = 0

    def warn(self, message: str) -> None:
        if len(self.warnings) < MAX_REPORTED_ISSUES:
            self.warnings.append(_display(message, 400))
        else:
            self.extra_warnings += 1

    def conflict(self, category: str, item: str, reason: str) -> None:
        if len(self.conflicts) < MAX_REPORTED_ISSUES:
            self.conflicts.append(_display(f'{LABELS[category]}「{item}」{reason}', 400))
        else:
            self.extra_conflicts += 1

    def skip(self, category: str, item: str, reason: str) -> None:
        self.categories[category].skipped += 1
        self.warn(f'{LABELS[category]}「{item}」已跳过。{reason}')

    def result(self, dry_run: bool) -> dict[str, Any]:
        return {
            'dry_run': dry_run, 'mode': self.mode, 'secrets_included': self.secrets_included,
            'categories': {key: asdict(value) for key, value in self.categories.items()},
            'warnings': [*self.warnings, *([f'另有 {self.extra_warnings} 条警告'] if self.extra_warnings else [])],
            'conflicts': [*self.conflicts, *([f'另有 {self.extra_conflicts} 条冲突'] if self.extra_conflicts else [])],
        }


def _display(value: str, limit: int = 100) -> str:
    return ''.join(char if char.isprintable() else '�' for char in value[:limit])


def _require_types(raw: dict[str, Any], kind: type, keys: tuple[str, ...]) -> None:
    for name in keys:
        if name in raw and type(raw[name]) is not kind:
            raise ValueError(f'字段 {name} 的类型不正确')


def _check_adb(workspace: Path, value: str, *, label: str, plan: ImportPlan) -> str:
    try:
        path = validate_adb_path(value, workspace)
    except ValueError:
        raise ValueError('ADB 路径必须是 adb 或工作区内的 adb / adb.exe') from None
    if not (which('adb') if path == 'adb' else Path(path).is_file()):
        plan.warn(f'{label}的 ADB 路径在本机不存在，请检查连接设置。')
    return path


def _validate_device(raw: dict[str, Any], workspace: Path, local: dict[str, DeviceConfig],
                     plan: ImportPlan) -> DeviceConfig:
    values = _fields(raw, DEVICE_FIELDS)
    _require_types(values, str, ('id', 'name', 'serial', 'adb_path'))
    _require_types(values, bool, ('enabled', 'safe_mode', 'queue_loop'))
    dev = DeviceConfig.from_dict(values)
    validate_device_id(dev.id)
    dev.serial = dev.serial.strip()
    if not dev.serial:
        raise ValueError('设备 serial 不能为空')
    dev.adb_path = _check_adb(workspace, dev.adb_path, label=f'模拟器「{dev.id}」', plan=plan)
    previous = local.get(dev.id)
    if previous is None:
        # Source paths are never restore destinations. The prefix also avoids Windows reserved names.
        digest = sha256(dev.id.encode()).hexdigest()[:12]
        path = workspace / f'.maaplus/configs/device-{dev.id}-{digest}.toml'
        if config_path(str(path), workspace) != path:
            raise ValueError('本机任务配置路径不能指向其他文件')
        dev.config_file = path.relative_to(workspace).as_posix()
        return dev
    fields = {'name': dev.name, 'serial': dev.serial, 'adb_path': dev.adb_path, 'enabled': dev.enabled,
              'safe_mode': dev.safe_mode, 'queue_loop': dev.queue_loop}
    if (dev.serial, dev.adb_path) != (previous.serial, previous.adb_path):
        fields.update(identity='', last_error='', last_error_run_id='', last_error_task='')
    return replace(previous, **fields)


def _validate_preset(raw: dict[str, Any]) -> QueuePreset:
    _require_types(raw, str, ('id', 'name', 'created_at', 'description'))
    _require_types(raw, int, ('rounds',))
    _require_types(raw, bool, ('rest',))
    if not str(raw.get('name', '')).strip() or raw.get('rounds', 1) < 1:
        raise ValueError('方案需填写名称和正整数循环轮数')
    items = validate_preset_items(raw.get('items'))
    return QueuePreset.from_dict({**raw, 'items': items, 'description': raw.get('description', '')[:300]})


def _validate_schedule(raw: dict[str, Any], scheduler: ScheduleManager, devices: dict[str, DeviceConfig],
                       presets: dict[str, QueuePreset], plan: ImportPlan) -> ScheduleRule:
    values = _fields(raw, SCHEDULE_FIELDS)
    _require_types(values, str, ('name', 'device_id', 'kind', 'time_hhmm', 'run_at', 'target_type', 'target_key'))
    _require_types(values, bool, ('enabled', 'auto_start', 'cut_in'))
    _require_types(values, int, ('interval_minutes',))
    if 'weekdays' in values and (not isinstance(values['weekdays'], list)
                                 or any(type(day) is not int for day in values['weekdays'])):
        raise ValueError('执行星期必须是整数列表')
    validate_task_times('', values.get('times'))
    validate_schedule_retry_settings(values.get('retry_limit', 0), values.get('retry_delay_minutes', 5))
    if not values.get('device_id') or validate_device_id(values['device_id']) not in devices:
        raise ValueError('执行模拟器不存在，请同时导入对应的模拟器')
    rule = ScheduleRule.from_dict({**values, 'options': {}})
    if is_countdown_rule(rule):
        raise ValueError('按任务倒计时自动生成的计划属于本机运行记录')
    if rule.target_type == 'preset':
        if rule.target_key not in presets:
            raise ValueError('引用的组合方案不存在，请同时导入对应的方案')
        validate_task_options('', values.get('options'))
    elif rule.target_type == 'task':
        spec = find_task(rule.target_key)
        if spec.key in INTERNAL_TASK_KEYS:
            raise ValueError(f'「{spec.name}」不能设为定时计划')
        rule.target_key = spec.key
        validate_task_times(spec.key, rule.times)
        rule.options = validate_task_options(spec.key, values.get('options'))
    enabled = rule.enabled
    scheduler.prepare_imported_rule(rule)
    if enabled and not rule.enabled:
        plan.warn(f'定时计划「{_display(rule.id)}」的单次时间已过，导入后保持停用。')
    return rule


Record = TypeVar('Record', DeviceConfig, QueuePreset, ScheduleRule)


def _merge_records(archive: BackupArchive, plan: ImportPlan, category: str, local: dict[str, Record],
                   parse: Callable[[dict[str, Any]], Record]) -> dict[str, Record]:
    changes = plan.categories[category]
    if not changes.selected:
        return local
    try:
        rows = _read_json(archive.files[FILES[category]])
        if not isinstance(rows, list):
            raise ValueError
    except (ValueError, RecursionError):
        plan.skip(category, LABELS[category], '文件应为有效的 JSON 列表。')
        return local

    result = local.copy() if plan.mode == 'merge' else {}
    seen = set()
    for index, raw in enumerate(rows, start=1):
        item_id = raw.get('id') if isinstance(raw, dict) else None
        if not isinstance(item_id, str) or not item_id.strip():
            plan.skip(category, f'第 {index} 项', '缺少有效的 ID。')
            continue
        label = _display(item_id)
        if item_id in seen:
            plan.skip(category, label, '备份内有重复 ID。')
            continue
        seen.add(item_id)
        previous = local.get(item_id)
        try:
            record = parse(raw)
            json_text(record.to_dict()).encode('utf-8')
        except (ValueError, TypeError, OSError, OverflowError, RecursionError) as exc:
            plan.skip(category, label, str(exc))
            if previous is not None:
                result[item_id] = previous
            continue
        if previous is not None and plan.mode == 'merge':
            changes.skipped += 1
            plan.conflict(category, label, '已存在，保留本机配置。')
            continue
        changes.accepted(previous is not None)
        result[item_id] = record
    if plan.mode == 'replace' and rows and not (changes.added or changes.overwritten):
        return local
    changes.removed = len(local.keys() - result.keys())
    return result


def _plan_task_configs(plan: ImportPlan, workspace: Path,
                       devices: dict[str, DeviceConfig], task_files: dict[str, bytes]) -> None:
    category = 'task_configs'
    changes = plan.categories[category]
    if not changes.selected:
        return
    bindings: dict[Path, list[str]] = {}
    for device in devices.values():
        try:
            path = config_path(device.config_file, workspace)
            if path.exists() and not path.is_file():
                raise ValueError
        except (ValueError, OSError):
            if device.id in task_files:
                plan.skip(category, device.id, '本机任务配置路径无效。')
            continue
        bindings.setdefault(path, []).append(device.id)
    for item_id in task_files.keys() - devices.keys():
        plan.skip(category, item_id, '本机没有对应的模拟器，请同时导入模拟器。')

    for path, ids in bindings.items():
        exists = path.is_file()
        proposals: dict[str, str | None] = {}
        for item_id in ids:
            if item_id not in task_files:
                if exists and plan.mode == 'replace':
                    proposals[item_id] = None
                continue
            try:
                raw = task_files[item_id].decode('utf-8-sig').replace('\r\n', '\n')
                settings = validate_toml_text(raw, path)
                _check_adb(workspace, settings.device.adb_path, label=f'任务配置「{item_id}」', plan=plan)
            except (ValueError, TypeError, OSError, OverflowError, RecursionError) as exc:
                plan.skip(category, item_id, str(exc))
                continue
            if exists and plan.mode == 'merge':
                changes.skipped += 1
                plan.conflict(category, item_id, '已存在，保留本机配置。')
                continue
            if active_safety_warnings(settings):
                plan.warn(f'任务配置「{item_id}」含需要确认的开关。运行相关任务前，请在配置页核对并确认。')
            proposals[item_id] = raw

        if not proposals:
            continue
        if len(proposals) != len(ids) or len(set(proposals.values())) != 1:
            for item_id, raw in proposals.items():
                if raw is not None:
                    changes.skipped += 1
                plan.conflict(category, item_id, '与其他模拟器共用本机文件，保留本机配置以避免相互覆盖。')
            continue
        content = next(iter(proposals.values()))
        plan.writes[path] = content
        for _ in proposals:
            if content is None:
                changes.removed += 1
            else:
                changes.accepted(exists)


def _redacted_push(raw: dict[str, Any], local: PushConfig, plan: ImportPlan) -> PushConfig:
    values = {key: value for key, value in raw.items() if key not in SECRETS}
    enabled = values.pop('enabled', False)
    if type(enabled) is not bool:
        raise ValueError('推送开关必须是布尔值')
    imported = PushConfig(**values)
    if enabled and not (imported.on_success or imported.on_failure):
        raise ValueError('至少选择一种任务结果')
    values = asdict(imported)
    local_values = asdict(local)
    if local.provider == imported.provider:
        values.update({key: local_values[key] for key in SECRETS})
    elif any(local_values[key] for key in SECRETS):
        values.update({key: local_values[key] for key in SECRETS | WEBHOOK_FIELDS | {'provider'}})
        plan.warn('备份与本机使用不同的推送服务，已保留本机的服务和凭证。')
    config = PushConfig(**values)
    if enabled:
        try:
            config.require_credentials()
        except ValueError:
            plan.warn('备份未包含推送凭证，本机也缺少所需凭证，自动推送保持停用。')
        else:
            config = replace(config, enabled=True)
    return config


def _plan_singletons(archive: BackupArchive, plan: ImportPlan, workspace: Path,
                     notifications: PushNotifications) -> None:
    for category, target in (('ui', ui_config_path(workspace)), ('notifications', notifications.path)):
        changes = plan.categories[category]
        if not changes.selected:
            continue
        exists = target.is_file()
        redacted = category == 'notifications' and not archive.secrets_included
        try:
            raw = _read_json(archive.files[FILES[category]])
            if category == 'ui':
                values = validate_and_normalize_ui_config(raw)
            else:
                if not isinstance(raw, dict):
                    raise ValueError('消息推送设置必须是 JSON 对象')
                push = _redacted_push(raw, notifications.config_snapshot(), plan) if redacted else PushConfig(**raw)
                values = push.storage_values()
            text = json_text(values)
            text.encode('utf-8')
        except (ValueError, TypeError, RecursionError, PushError) as exc:
            reason = str(exc) if category == 'ui' or isinstance(exc, PushError) else '消息推送设置格式无效。'
            plan.skip(category, LABELS[category], reason)
            continue
        if exists and plan.mode == 'merge' and not redacted:
            changes.skipped += 1
            plan.conflict(category, LABELS[category], '已存在，保留本机配置。')
            continue
        changes.accepted(exists)
        plan.writes[target] = text


def plan_import(
    archive: BackupArchive, *, workspace: Path, devices: dict[str, DeviceConfig], presets: dict[str, QueuePreset],
    schedules: dict[str, ScheduleRule], scheduler: ScheduleManager, notifications: PushNotifications,
    mode: str, categories: list[str] | None,
) -> ImportPlan:
    if mode not in ('merge', 'replace'):
        raise ValueError('导入模式必须是 merge 或 replace')
    if categories is not None and (not isinstance(categories, list)
                                   or any(not isinstance(key, str) or key not in CATEGORIES for key in categories)):
        raise ValueError('导入类别无效')
    task_files = {match[1]: data for name, data in archive.files.items() if (match := TASK_CONFIG_NAME.fullmatch(name))}
    present = {category for category, name in FILES.items() if name in archive.files}
    if task_files:
        present.add('task_configs')
    selected = present if categories is None else present.intersection(categories)
    plan = ImportPlan(mode, {c: CategoryChanges(c in present, c in selected) for c in CATEGORIES}, archive.secrets_included)

    final_devices = _merge_records(archive, plan, 'devices', devices,
                                   lambda raw: _validate_device(raw, workspace, devices, plan))
    final_presets = _merge_records(archive, plan, 'presets', presets, _validate_preset)
    configured_rules = {key: rule for key, rule in schedules.items() if not is_countdown_rule(rule)}
    final_rules = _merge_records(archive, plan, 'schedules', configured_rules,
                                 lambda raw: _validate_schedule(raw, scheduler, final_devices, final_presets, plan))
    if final_devices != devices:
        plan.devices = final_devices
    if final_presets != presets:
        plan.presets = final_presets
    kept_countdowns = {key: rule for key, rule in schedules.items()
                       if key not in configured_rules and rule.device_id in final_devices}
    merged_schedules = {**kept_countdowns, **final_rules}
    if merged_schedules != schedules:
        plan.schedules = merged_schedules
    if plan.devices is not None or plan.presets is not None:
        for rule in final_rules.values():
            if rule.device_id in devices and rule.device_id not in final_devices:
                plan.warn(f'本机定时计划「{_display(rule.id)}」引用的模拟器将被移除。')
            if rule.target_type == 'preset' and rule.target_key in presets and rule.target_key not in final_presets:
                plan.warn(f'本机定时计划「{_display(rule.id)}」引用的组合方案将被移除。')

    _plan_task_configs(plan, workspace, final_devices, task_files)
    configs = plan.categories['task_configs']
    if not (configs.added or configs.overwritten):
        plan.writes = {path: content for path, content in plan.writes.items() if content is not None}
        configs.removed = 0
    for device_id in final_devices.keys() - devices.keys():
        target = config_path(final_devices[device_id].config_file, workspace)
        if plan.writes.get(target) is None and not target.is_file():
            plan.warn(f'模拟器「{device_id}」导入后没有任务配置文件。')
    _plan_singletons(archive, plan, workspace, notifications)
    return plan


def apply_files(workspace: Path, writes: dict[Path, str | None], synchronize: Callable[[], None]) -> str | None:
    """Save originals first, then reverse every completed write if any step fails."""
    if not writes:
        return None
    name = f'backup-before-import-{now_dt():%Y%m%dT%H%M%S.%f}'
    originals: dict[Path, Path | None] = {}
    replaced: list[Path] = []
    try:
        folder = within_project(workspace / '.maaplus/console' / name, workspace)
        folder.mkdir(parents=True, exist_ok=False, mode=0o700)
        targets = {within_project(path, workspace): value for path, value in writes.items()}
        if len(targets) != len(writes):
            raise ValueError('检测到重复写入目标')
        for path in targets:
            original = None
            if path.exists():
                original = folder / 'files' / path.relative_to(workspace)
                original.parent.mkdir(parents=True, exist_ok=True)
                copyfile(path, original)
            originals[path] = original
        atomic_write_text(folder / 'import-journal.json', json_text({
            'files': {path.relative_to(workspace).as_posix(): original is not None for path, original in originals.items()},
        }))
        for path, text in targets.items():
            if text is None:
                path.unlink()
            else:
                atomic_write_text(path, text)
            replaced.append(path)
        synchronize()
    except Exception as error:
        failures = []
        for path in reversed(replaced):
            try:
                original = originals[path]
                if original is None:
                    path.unlink(missing_ok=True)
                else:
                    atomic_copy_file(original, path)
            except OSError:
                failures.append(path.relative_to(workspace).as_posix())
        if failures:
            logger.error('配置导入回滚失败，共 %d 个文件，请查看 %s', len(failures), name)
            raise BackupApplyError(f'导入失败，部分文件无法恢复。请检查回滚目录 {name}。') from None
        if isinstance(error, BackupApplyError):
            raise BackupApplyError(f'导入失败，原配置文件已恢复。{error}备份目录 {name}。') from None
        if replaced:
            raise BackupApplyError(f'导入失败，已恢复原配置。备份目录 {name}。') from None
        raise BackupApplyError('无法写入导入文件，本机配置未发生变更。') from None
    return name
