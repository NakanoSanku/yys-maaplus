"""Plan and apply transactional console restores, with the original archive API."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
import logging
from pathlib import Path
from shutil import copyfile, which
from typing import Any, Callable, TypeVar

from .. import backup_crypto as backup_crypto
from ..accounts import account_id, parse_accounts
from ..atomic_io import atomic_write_bytes
from ..notifications import PushConfig, PushError, PushNotifications
from ..paths import within_project
from ..persistence import device_state_root
from ..tasks import INTERNAL_TASK_KEYS, find_task, validate_task_options, validate_task_times
from .backup_archive import (
    CATEGORIES, DEVICE_FIELDS, END_OF_DIRECTORY as END_OF_DIRECTORY, FILES,
    FORMAT_VERSION as FORMAT_VERSION, LABELS, MANIFEST as MANIFEST, MAX_ENTRIES,
    MAX_EXPANDED_BYTES as MAX_EXPANDED_BYTES, MAX_JSON_UPLOAD_BYTES as MAX_JSON_UPLOAD_BYTES,
    MAX_STATE_BYTES, MAX_UPLOAD_BYTES as MAX_UPLOAD_BYTES, PRESET_ITEM_FIELDS as PRESET_ITEM_FIELDS,
    SCHEDULE_FIELDS, SECRETS, STATE_FILE, STATE_JOURNALS, TASK_CONFIG_NAME, WEBHOOK_FIELDS,
    BackupArchive, _binding, _fields, _read_json, _validated_account_state,
    json_text, make_export as make_export, pack_export as pack_export, read_archive as read_archive,
)
from .config_store import validate_toml_text
from .models import (DeviceConfig, QueuePreset, ScheduleRule, atomic_copy_file, atomic_write_text,
                     now_dt, validate_schedule_retry_settings)
from .paths import config_path, validate_adb_path, validate_device_id
from .plans import validate_preset_items
from .safety import active_safety_warnings
from .scheduler import ScheduleManager, is_countdown_rule
from .ui_config import ui_config_path, validate_and_normalize_ui_config


MAX_REPORTED_ISSUES = 200
logger = logging.getLogger(__name__)


class BackupApplyError(RuntimeError):
    """A restore failed during persistence or synchronization."""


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
    writes: dict[Path, str | bytes | None] = field(default_factory=dict)
    requires_webhook_confirmation: bool = False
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
            'requires_webhook_confirmation': self.requires_webhook_confirmation,
            'categories': {key: asdict(value) for key, value in self.categories.items()
                           if key != 'account_state' or value.present},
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
    # Classify source aliases without letting an archive choose a local write destination.
    source_config = values.pop('config_file', 'config.toml')
    incoming = parse_accounts(values.pop('accounts', {}))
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
    else:
        fields = {'name': dev.name, 'serial': dev.serial, 'adb_path': dev.adb_path, 'enabled': dev.enabled,
                  'safe_mode': dev.safe_mode, 'queue_loop': dev.queue_loop}
        if 'daily_runtime_limit_minutes' in values:
            fields['daily_runtime_limit_minutes'] = dev.daily_runtime_limit_minutes
        if (dev.serial, dev.adb_path) != (previous.serial, previous.adb_path):
            fields.update(identity='', last_error='', last_error_run_id='', last_error_task='')
        dev = replace(previous, **fields)
    if 'accounts' not in raw:
        return dev
    by_source = {source_config: dev.config_file} if isinstance(source_config, str) else {}
    dev.accounts = {}
    for key, profile in incoming.items():
        path = by_source.get(profile.config_file)
        if path is None:
            digest = sha256(f'{dev.id}/{key}'.encode()).hexdigest()[:12]
            target = workspace / f'.maaplus/configs/account-{dev.id}-{key}-{digest}.toml'
            if previous and key in previous.accounts and previous.accounts[key].config_file != dev.config_file:
                target = config_path(previous.accounts[key].config_file, workspace)
            path = target.relative_to(workspace).as_posix()
            if config_path(path, workspace) != target:
                raise ValueError('本机分账号配置路径不能指向其他文件')
            by_source[profile.config_file] = path
        dev.accounts[key] = replace(profile, config_file=path)
    return dev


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
    _require_types(values, str, ('name', 'device_id', 'kind', 'time_hhmm', 'run_at', 'target_type', 'target_key', 'account_id'))
    _require_types(values, bool, ('enabled', 'auto_start', 'cut_in'))
    _require_types(values, int, ('interval_minutes',))
    if 'weekdays' in values and (not isinstance(values['weekdays'], list)
                                 or any(type(day) is not int for day in values['weekdays'])):
        raise ValueError('执行星期必须是整数列表')
    validate_task_times('', values.get('times'))
    validate_schedule_retry_settings(values.get('retry_limit', 0), values.get('retry_delay_minutes', 5))
    if not values.get('device_id') or validate_device_id(values['device_id']) not in devices:
        raise ValueError('执行模拟器不存在，请同时导入对应的模拟器')
    if (selected_account := values.get('account_id')) and account_id(selected_account) not in devices[values['device_id']].accounts:
        raise ValueError('定时任务引用的账号不存在，请同时导入对应的设备账号')
    rule = ScheduleRule.from_dict({**values, 'options': {}})
    if is_countdown_rule(rule):
        raise ValueError('按任务倒计时自动生成的计划属于本机运行记录')
    if rule.target_type == 'preset':
        if rule.target_key not in presets:
            raise ValueError('引用的组合方案不存在，请同时导入对应的方案')
        if any(item.get('account_id') and item['account_id'] not in devices[rule.device_id].accounts
               for item in presets[rule.target_key].items):
            raise ValueError('定时方案步骤引用了该设备上不存在的账号')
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
            if isinstance(previous, DeviceConfig) and isinstance(record, DeviceConfig):
                added = {key: profile for key, profile in record.accounts.items()
                         if key not in previous.accounts
                         and all((old.server, old.role) != (profile.server, profile.role)
                                 for old in previous.accounts.values())}
                if added:
                    result[item_id] = replace(previous, accounts={**previous.accounts, **added})
                    changes.accepted(True)
                    continue
            if category == 'presets' and _validate_preset(previous.to_dict()) == record:
                continue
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
                       devices: dict[str, DeviceConfig], task_files: dict[tuple[str, str], bytes]) -> None:
    category = 'task_configs'
    changes = plan.categories[category]
    if not changes.selected:
        return
    bindings: dict[Path, list[tuple[str, str]]] = {}
    known = set()
    for device in devices.values():
        paths = {'': device.config_file, **{key: profile.config_file for key, profile in device.accounts.items()}}
        for key, config_file in paths.items():
            item_id = device.id, key
            known.add(item_id)
            try:
                path = config_path(config_file, workspace)
                if path.exists() and not path.is_file():
                    raise ValueError
            except (ValueError, OSError):
                if item_id in task_files:
                    plan.skip(category, '/'.join(filter(None, item_id)), '本机任务配置路径无效。')
                continue
            bindings.setdefault(path, []).append(item_id)
    for item_id in task_files.keys() - known:
        plan.skip(category, '/'.join(filter(None, item_id)), '本机没有对应的模拟器或账号，请同时导入资料。')

    for path, ids in bindings.items():
        exists = path.is_file()
        proposals: dict[str, bytes | None] = {}
        for item_id in ids:
            label = '/'.join(filter(None, item_id))
            if item_id not in task_files:
                if exists and plan.mode == 'replace' and not item_id[1]:
                    proposals[label] = None
                continue
            try:
                raw = task_files[item_id]
                settings = validate_toml_text(raw.decode('utf-8-sig'), path)
                _check_adb(workspace, settings.device.adb_path, label=f'任务配置「{label}」', plan=plan)
            except (ValueError, TypeError, OSError, OverflowError, RecursionError) as exc:
                plan.skip(category, label, str(exc))
                continue
            if exists and plan.mode == 'merge':
                changes.skipped += 1
                plan.conflict(category, label, '已存在，保留本机配置。')
                continue
            if active_safety_warnings(settings):
                plan.warn(f'任务配置「{label}」含需要确认的开关。运行相关任务前，请在配置页核对并确认。')
            proposals[label] = raw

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
    values['allow_private_webhook'] = local.allow_private_webhook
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
                local = notifications.config_snapshot()
                if not redacted and exists and plan.mode == 'merge':
                    changes.skipped += 1
                    plan.conflict(category, LABELS[category], '已存在，保留本机配置。')
                    continue
                push = _redacted_push(raw, local, plan) if redacted else _import_push(raw, local)
                new_targets = _webhook_destinations(push) - _webhook_destinations(local)
                if new_targets:
                    from urllib.parse import urlsplit

                    plan.requires_webhook_confirmation = True
                    for name, url in sorted(new_targets, key=lambda entry: (entry[0] or '', entry[1])):
                        parts = urlsplit(url)
                        plan.warn(f'新的 Webhook 目标「{name or "默认渠道"}」{parts.scheme}://{parts.netloc}，请核对并确认。')
                values = notifications.storage_document(push)
            text = json_text(values)
            text.encode('utf-8')
        except (ValueError, TypeError, RecursionError, PushError) as exc:
            reason = str(exc) if category == 'ui' or isinstance(exc, PushError) else '消息推送设置格式无效。'
            plan.skip(category, LABELS[category], reason)
            continue
        if category == 'ui' and exists and plan.mode == 'merge':
            changes.skipped += 1
            plan.conflict(category, LABELS[category], '已存在，保留本机配置。')
            continue
        changes.accepted(exists)
        plan.writes[target] = text


def _import_push(raw, local):
    """Trust local LAN overrides only; the archive supplies destinations and credentials."""
    channels = raw.get('channels', {})
    if not isinstance(channels, dict) or any(not isinstance(options, dict) for options in channels.values()):
        raise ValueError('命名推送渠道格式无效')
    return PushConfig(**{**raw, 'allow_private_webhook': local.allow_private_webhook, 'channels': {
        name: {**options, 'allow_private_webhook': local.channels.get(name, {}).get('allow_private_webhook', False)}
        for name, options in channels.items()
    }})


def _webhook_destinations(config):
    entries = [(None, config), *((name, PushConfig(**options)) for name, options in config.channels.items())]
    return {(name, target.url) for name, target in entries if target.provider == 'webhook' and target.url}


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
    task_files = {(match[1], match[2] or ''): data for name, data in archive.files.items()
                  if (match := TASK_CONFIG_NAME.fullmatch(name))}
    present = {category for category, name in FILES.items() if name in archive.files}
    if task_files:
        present.add('task_configs')
    if STATE_FILE in archive.files:
        present.add('account_state')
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
                       if key not in configured_rules and rule.device_id in final_devices
                       and (not rule.account_id or rule.account_id in final_devices[rule.device_id].accounts)}
    merged_schedules = {**kept_countdowns, **final_rules}
    if merged_schedules != schedules:
        plan.schedules = merged_schedules
    if plan.devices is not None or plan.presets is not None:
        for rule in final_rules.values():
            if rule.device_id in devices and rule.device_id not in final_devices:
                plan.warn(f'本机定时计划「{_display(rule.id)}」引用的模拟器将被移除。')
            if rule.target_type == 'preset' and rule.target_key in presets and rule.target_key not in final_presets:
                plan.warn(f'本机定时计划「{_display(rule.id)}」引用的组合方案将被移除。')
            device = final_devices.get(rule.device_id)
            if device is not None and rule.account_id and rule.account_id not in device.accounts:
                raise ValueError(f'定时计划「{_display(rule.id)}」仍在使用此设备账号，请同时导入定时计划')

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
    _plan_account_state(archive, plan, workspace, final_devices)
    return plan


def _plan_account_state(archive, plan, workspace, devices):
    category = 'account_state'
    changes = plan.categories[category]
    if not changes.selected:
        return
    records = _read_json(archive.files[STATE_FILE])
    if not isinstance(records, list) or len(records) > MAX_ENTRIES:
        raise ValueError('备份账号状态格式无效')
    for row in records:
        if not isinstance(row, dict) or row.keys() != {'device', 'account', 'binding', 'journals'}:
            raise ValueError('备份账号状态条目无效')
        key, account, journals = row['device'], row['account'], row['journals']
        if (not isinstance(key, str) or not isinstance(account, str)
                or not isinstance(journals, dict) or journals.keys() - set(STATE_JOURNALS)):
            raise ValueError('备份账号状态条目无效')
        device = devices.get(key)
        label = '/'.join(filter(None, (key, account)))
        if (not device or not device.identity or (account and account not in device.accounts)
                or row['binding'] != _binding(device, account)):
            plan.skip(category, label, '本机设备尚未绑定同一账号，保留本机状态。')
            continue
        root = device_state_root(workspace, device.identity, account)
        for name, journal in journals.items():
            path = within_project(root / (name + '.json'), root)
            content = json_text(_validated_account_state(journal, name))
            if len(content.encode('utf-8')) > MAX_STATE_BYTES:
                raise ValueError('单份校准或日报文件超出备份大小限制')
            if path in plan.writes:
                raise ValueError('备份包含重复账号状态')
            if path.is_file() and plan.mode == 'merge':
                changes.skipped += 1
                plan.conflict(category, label, '已存在，保留本机记录。')
                continue
            changes.accepted(path.is_file())
            plan.writes[path] = content


def apply_files(workspace: Path, writes: dict[Path, str | bytes | None], synchronize: Callable[[], None]) -> str | None:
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
            elif isinstance(text, bytes):
                atomic_write_bytes(path, text)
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
