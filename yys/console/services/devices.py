"""Device discovery, configuration, accounts, and task defaults."""
from __future__ import annotations

from ...bootstrap import DeviceLeaseBusy, device_lease
from ...paths import within_project
from ...persistence import Journal, ROSTER_CATALOG_JOURNAL, device_state_root
from ..config_store import TaskFormDefaults, task_form_defaults
from ..discovery import discover_devices
from ..models import DeviceConfig, TERMINAL_QUEUE_STATUSES
from ..paths import config_path as resolve_config_path, validate_adb_path
from ..task_info import task_catalog
from ..worker import serialized_config, serialized_lifecycle
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any
import shutil
from .common import QueueEditConflict


class DeviceService:
    def _account_for(self, device_id, requested=''):
        device = self._ensure_device(device_id)
        if requested is not None and not isinstance(requested, str):
            raise ValueError('账号 ID 必须是字符串')
        if requested:
            if requested not in device.accounts:
                raise ValueError('此设备尚未配置目标账号')
            return requested
        if not device.accounts:
            return ''
        if len(device.accounts) == 1:
            return next(iter(device.accounts))
        root = device_state_root(self.workspace_dir, device.identity or device.serial)
        active = Journal('active_account', root).read().get('id')
        if active in device.accounts:
            return active
        raise ValueError('请为多账号设备选择任务所属账号')

    def _device_state_root(self, device_id: str, account='') -> Path | None:
        with self._lock:
            device = self._devices.get(device_id)
            identity = (device.identity or device.serial) if device else ''
            if not identity:
                return None
            if device.accounts:
                try:
                    account = self._account_for(device_id, account)
                except ValueError:
                    if account:
                        raise
                    return None
            return device_state_root(self.workspace_dir, identity, account)

    def get_roster_presets(self, device_id: str, account_id='') -> dict[str, Any]:
        root = self._device_state_root(device_id, account_id)
        if root is None:
            raise KeyError(f'Unknown device: {device_id}')
        catalog = Journal(ROSTER_CATALOG_JOURNAL, root=root)
        within_project(catalog.path, root)
        stored = catalog.read()
        return {'updated_at': stored.get('updated_at', ''), 'groups': stored.get('groups', [])}

    def list_pending_journals(self, device_id: str, account_id: str = '') -> list[dict[str, Any]]:
        from ...pending_journals import list_pending

        self._ensure_device(device_id)
        root = self._device_state_root(device_id, self._account_for(device_id, account_id))
        if root is None:
            raise ValueError('此设备尚未绑定记录目录')
        return list_pending(root)

    def resolve_pending_journal(self, device_id: str, account_id: str, *, journal, entry, revision, outcome, confirm):
        from ...pending_journals import resolve_pending

        with self._lifecycle_lock:
            device = self._ensure_device(device_id)
            if not device.identity:
                raise QueueEditConflict('设备尚未确认身份，请先接入该设备再核对记录')
            root = self._device_state_root(device_id, self._account_for(device_id, account_id))
            try:
                with device_lease(device.identity):
                    return resolve_pending(root, journal, entry, revision, outcome, confirm=confirm)
            except DeviceLeaseBusy as error:
                raise QueueEditConflict('设备正在执行任务，请停止后再核对记录') from error

    @serialized_config
    def get_task_defaults(self, device_id: str, account_id: str = '') -> TaskFormDefaults:
        device = self._ensure_device(device_id)
        if account_id or len(device.accounts) == 1:
            profile = device.accounts[self._account_for(device_id, account_id)]
        elif device.accounts:
            root = device_state_root(self.workspace_dir, device.identity or device.serial)
            active = Journal('active_account', root).read().get('id')
            profile = device.accounts.get(active, device)
        else:
            profile = device
        path = resolve_config_path(profile.config_file, self.workspace_dir)
        try:
            defaults = task_form_defaults(path.read_text(encoding='utf-8-sig'), path)
        except FileNotFoundError as exc:
            raise ValueError('设备配置文件不存在，请检查设备配置') from exc
        except (OSError, ValueError) as exc:
            raise ValueError('设备配置不可用，请检查配置文件') from exc
        return {task: values.copy() for task, values in defaults.items()}

    def list_tasks(self) -> list[dict[str, Any]]:
        return task_catalog()

    def discover(self, *, adb_path: str = 'adb') -> list[dict[str, Any]]:
        adb_path = validate_adb_path(adb_path, self.workspace_dir)
        groups = discover_devices(
            adb_path=adb_path,
            toolkit_finder=self._toolkit_finder,
            runner=self._discovery_runner,
            include_toolkit=False,
        )
        # A PATH installation is represented by the portable name accepted by the device editor.
        resolved = shutil.which(adb_path)
        return [{**group.to_dict(), 'adb_path': adb_path if group.adb_path == resolved else group.adb_path}
                for group in groups]

    def list_devices(self) -> list[dict[str, Any]]:
        with self._lock:
            worker_snaps = self.pool.all_snapshots()
            sched_state = self.scheduler.list_state()
            rules_by_dev: dict[str, list[str]] = {}
            for rule in sched_state['rules']:
                if rule.get('enabled') and rule.get('next_run_at'):
                    rules_by_dev.setdefault(rule['device_id'], []).append(rule['next_run_at'])
            output: list[dict[str, Any]] = []
            for dev in self._devices.values():
                worker = worker_snaps.get(dev.id, {})
                queue_items = self._queues.get(dev.id, [])
                if wait := next((q for q in queue_items if q.status == 'maintenance_wait'), None):
                    worker = {**worker, 'state': 'maintenance_wait', 'game_maintenance': deepcopy(wait.game_maintenance)}
                pending_count = sum(1 for item in queue_items if item.status == 'pending')
                next_runs = sorted(rules_by_dev.get(dev.id, ()))
                try:
                    account = self._account_for(dev.id) if dev.accounts else ''
                except (ValueError, OSError):
                    account = ''
                output.append({
                    **dev.to_dict(),
                    'current_account_id': account,
                    'worker': worker,
                    'manual_hold': deepcopy(self._manual_holds.get(dev.id)),
                    'queue_length': sum(item.status not in TERMINAL_QUEUE_STATUSES for item in queue_items),
                    'pending_count': pending_count,
                    'next_schedule_at': next_runs[0] if next_runs else '',
                })
            return output

    @staticmethod
    def _validate_device_booleans(payload: dict[str, Any]) -> None:
        for name in ('enabled', 'safe_mode'):
            if name in payload and type(payload[name]) is not bool:
                raise ValueError(f'{name} must be boolean')

    @serialized_lifecycle
    def delete_device(self, device_id: str) -> None:
        worker = self.pool.get(device_id)
        if worker.status_snapshot()['state'] not in ('idle', 'error'):
            raise ValueError('设备正在运行中，请先停止后再删除')
        with self._lock:
            prev_device = self._devices.pop(device_id, None)
            prev_queue_present = device_id in self._queues
            removed = self._queues.pop(device_id, [])
            removed_plans = {}
            for group_id in {item.group_id for item in removed if item.group_id}:
                if group_id in self._plan_runs:
                    removed_plans[group_id] = self._plan_runs.pop(group_id)
            prev_hold_present = device_id in self._manual_holds
            prev_hold = self._manual_holds.pop(device_id, None)
            try:
                self._save_devices_locked()
                self._save_queues_locked()
            except BaseException:
                if prev_device is not None:
                    self._devices[device_id] = prev_device
                if prev_queue_present:
                    self._queues[device_id] = removed
                self._plan_runs.update(removed_plans)
                if prev_hold_present and prev_hold is not None:
                    self._manual_holds[device_id] = prev_hold
                raise
            devices_copy = list(self._devices.values())
        self.pool.sync_devices(devices_copy)
        self.broadcaster.publish({'type': 'devices_updated'})
        # Its schedules would otherwise come due forever and only add "missed" notices.
        if self.scheduler.delete_rules_for_device(device_id):
            with self._lock:
                if self._prune_schedule_retries_locked():
                    self._save_completion_progress_locked()
                self._publish_schedules()

    def _ensure_device(self, device_id: str) -> DeviceConfig:
        with self._lock:
            dev = self._devices.get(device_id)
        if dev is None:
            raise KeyError(f'Unknown device: {device_id}')
        return dev

    def _configured_devices(self):
        with self._lock:
            return [replace(device) for device in self._devices.values()]
