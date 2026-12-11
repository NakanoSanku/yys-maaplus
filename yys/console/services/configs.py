"""Task configuration, profiles and workspace backups."""
from __future__ import annotations

from .. import backup
from ..config_store import (
    create_config_from_example, read_config_view, render_form_patch, save_raw_toml,
    validate_toml_text
)
from ..models import ScheduleRule
from ..paths import config_path as resolve_config_path, validate_adb_path
from ..ui_config import load_ui_config, save_ui_config as persist_ui_config
from ..worker import serialized_config
from pathlib import Path
from typing import Any
from .common import QueueEditConflict


class ConfigService:
    def _config_path_for(self, *, device_id: str = '', config_file: str = '') -> Path:
        if device_id:
            dev = self._ensure_device(device_id)
            target = config_file or dev.config_file
        else:
            target = config_file or 'config.toml'
        return resolve_config_path(target, self.workspace_dir)

    @serialized_config
    def get_config(self, *, device_id: str = '', config_file: str = '', backup: bool = False) -> dict[str, Any]:
        path = self._config_path_for(device_id=device_id, config_file=config_file)
        if backup:
            path = path.with_name(path.name + '.bak')
            if path.is_symlink() or not path.is_file():
                raise ValueError('当前配置没有可用备份')
        return read_config_view(path, fallback_dir=self.workspace_dir)

    @serialized_config
    def apply_config_profile(self, name: str, *, config_file='', device_id='', dry_run=True, confirmed=False):
        from ...profiles import apply_profile
        from ..hot_config import protect_running_profile

        path = self._config_path_for(device_id=device_id, config_file=config_file)
        result = apply_profile(path, name, dry_run=dry_run, confirmed=confirmed,
                               before_save=lambda settings: protect_running_profile(self, path, settings))
        if result['saved']:
            self.broadcaster.publish({'type': 'task_defaults_updated'})
        return result

    @serialized_config
    def save_config(
        self,
        *,
        device_id: str = '',
        config_file: str = '',
        raw_toml: str | None = None,
        patch: dict[str, Any] | None = None,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        from ..hot_config import protect_running_profile

        path = self._config_path_for(device_id=device_id, config_file=config_file)
        form_edit = raw_toml is None
        if form_edit:
            raw_toml = render_form_patch(path, patch or {}, fallback_dir=self.workspace_dir)
        settings = validate_toml_text(raw_toml, path)
        validate_adb_path(settings.device.adb_path, self.workspace_dir)
        hot_reload = protect_running_profile(self, path, settings)
        result = save_raw_toml(path, raw_toml, confirmed=confirmed, preserve_newlines=form_edit)
        if result['saved']:
            result['hot_reload'] = hot_reload
            self.broadcaster.publish({'type': 'task_defaults_updated'})
        return result

    @serialized_config
    def create_config_from_example(self, *, config_file: str = 'config.toml') -> dict[str, Any]:
        target = config_file or 'config.toml'
        path = resolve_config_path(target, self.workspace_dir)
        result = create_config_from_example(path, fallback_dir=self.workspace_dir)
        if result['created']:
            self.broadcaster.publish({'type': 'task_defaults_updated'})
        return result

    @serialized_config
    def get_ui_config(self) -> dict[str, Any]:
        return load_ui_config(self.workspace_dir)

    @serialized_config
    def save_ui_config(self, payload: Any) -> dict[str, Any]:
        saved = persist_ui_config(self.workspace_dir, payload)
        self.broadcaster.publish({'type': 'ui_config_updated', 'ui_config': saved})
        return saved

    def export_backup(self, *, include_secrets: bool = False, password: str = '',
                      include_state: bool = False) -> tuple[bytes, str]:
        with (self._config_lock, self._lock, self.scheduler.locked_rules() as rules,
              self.notifications.locked_settings()):
            files = backup.make_export(
                self.workspace_dir, devices=self._devices, presets=self._presets, schedules=rules,
                ui=self.get_ui_config(), push=self.notifications.config_snapshot(), include_secrets=include_secrets,
                include_state=include_state,
            )
        return backup.pack_export(files, include_secrets=include_secrets, password=password)

    def import_backup(self, content: bytes, *, dry_run: bool = False, mode: str = 'merge',
                      categories: list[str] | None = None, confirm_webhook: bool = False,
                      password: str = '') -> dict[str, Any]:
        if type(confirm_webhook) is not bool or not isinstance(password, str):
            raise ValueError('导入口令或 Webhook 确认格式无效')
        archive = backup.read_archive(content, password=password)
        # Wait for scheduled hand-offs before locking out both scheduled and manual starts.
        with (self.scheduler.suspend_polling(), self._lifecycle_lock, self._config_lock, self._lock,
              self.scheduler.locked_rules() as rules, self.notifications.locked_settings()):
            if self._closed:
                raise RuntimeError('控制台服务已关闭')
            if (any(worker['state'] not in ('idle', 'error') for worker in self.pool.all_snapshots().values())
                    or any(item.status in ('running', 'paused') for queue in self._queues.values() for item in queue)):
                raise QueueEditConflict('有任务正在运行或暂停，请先停止任务再导入配置。')
            plan = backup.plan_import(
                archive, workspace=self.workspace_dir, devices=self._devices, presets=self._presets, schedules=rules,
                scheduler=self.scheduler, notifications=self.notifications, mode=mode, categories=categories,
            )
            if dry_run:
                return plan.result(dry_run=True)
            if plan.requires_webhook_confirmation and not confirm_webhook:
                raise QueueEditConflict('备份包含新的 Webhook 目标，请先核对预览并确认。')
            name = self._apply_backup_locked(plan, rules)
            return {**plan.result(dry_run=False), 'backup_dir': name}

    def _apply_backup_locked(self, plan: backup.ImportPlan, previous_rules: dict[str, ScheduleRule]) -> str | None:
        writes = plan.writes.copy()
        removed_device_ids = set(self._devices) - set(plan.devices) if plan.devices is not None else set()
        pruned_groups = {
            item.group_id
            for dev_id in removed_device_ids
            for item in self._queues.get(dev_id, ())
            if item.group_id
        }
        pruned_state = bool(
            removed_device_ids
            and (any(dev_id in self._queues for dev_id in removed_device_ids)
                 or any(dev_id in self._manual_holds for dev_id in removed_device_ids)
                 or any(group_id in self._plan_runs for group_id in pruned_groups))
        )
        if plan.devices is not None:
            writes[self._devices_path] = backup.json_text({'devices': [dev.to_dict() for dev in plan.devices.values()]})
        if plan.presets is not None or pruned_state:
            queues = {
                dev_id: [item.to_dict() for item in queue]
                for dev_id, queue in self._queues.items()
                if dev_id not in removed_device_ids
            }
            payload = self._queues_payload_locked(queues, plan.presets if plan.presets is not None else self._presets)
            if removed_device_ids:
                payload['manual_holds'] = {k: v for k, v in payload['manual_holds'].items() if k not in removed_device_ids}
                payload['plan_runs'] = {k: v for k, v in payload['plan_runs'].items() if k not in pruned_groups}
            writes[self._queues_path] = backup.json_text(payload)
        if plan.schedules is not None:
            writes[self.scheduler.path] = backup.json_text(self.scheduler.rules_payload(plan.schedules))

        def synchronize() -> None:
            syncing_devices = False
            try:
                if plan.schedules is not None:
                    self.scheduler.install_rules(plan.schedules)
                if plan.devices is not None:
                    syncing_devices = True
                    self.pool.sync_devices(list(plan.devices.values()))
            except Exception:
                try:
                    try:
                        if plan.schedules is not None:
                            self.scheduler.install_rules(previous_rules)
                    finally:
                        if syncing_devices:
                            self.pool.sync_devices(list(self._devices.values()))
                except Exception:
                    raise backup.BackupApplyError('设备或定时状态无法完全恢复，请重启控制台核对。') from None
                raise
            if plan.devices is not None:
                self._devices = plan.devices
                for dev_id in removed_device_ids:
                    self._queues.pop(dev_id, None)
                    self._manual_holds.pop(dev_id, None)
                for group_id in pruned_groups:
                    self._plan_runs.pop(group_id, None)
            if plan.presets is not None:
                self._presets = plan.presets

        name = backup.apply_files(self.workspace_dir, writes, synchronize)
        if plan.devices is not None:
            self.broadcaster.publish({'type': 'devices_updated'})
        if plan.presets is not None:
            self.broadcaster.publish({'type': 'presets_updated', 'presets': self.list_presets()})
        if plan.schedules is not None:
            self._publish_schedules()
        if any(path.suffix.lower() == '.toml' for path in writes):
            self.broadcaster.publish({'type': 'task_defaults_updated', 'from_backup': True})
        if backup.ui_config_path(self.workspace_dir) in writes:
            self.broadcaster.publish({'type': 'ui_config_updated', 'ui_config': self.get_ui_config()})
        if self.notifications.path in writes:
            self.broadcaster.publish({'type': 'notifications_updated'})
        return name
