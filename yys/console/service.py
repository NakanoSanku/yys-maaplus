"""Pure domain service coordinating devices, queues, presets, workers, schedules, and logs."""
from __future__ import annotations


from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import replace
import random
import sqlite3
import threading
from typing import Any, Callable
from uuid import uuid4

from ..health_monitor import HealthMonitor
from ..bootstrap import resolve_device_identity
from ..notifications import PushNotifications
from ..accounts import parse_accounts, runtime_limit, verify_account_binding
from ..persistence import device_state_root
from .config_store import (
    read_config_view,
)
from .safety import confirm_account_profiles
from .cleanup import CleanupManager
from .device_input import IdleInputFn
from .paths import config_path as resolve_config_path, validate_adb_path, validate_device_id
from .worker import serialized_lifecycle, serialized_config
from .runtime_limits import RuntimeLimits
from .history import (
    append_queue_history as append_queue_history,
    scan_run_history,
)
from .logs import (
    DeviceLogStore,
    EventBroadcaster,
    ensure_log_capture_installed,
)
from .models import (
    DeviceConfig,
    QueueItem,
    QueuePreset,
    TERMINAL_QUEUE_STATUSES,
    new_id,
    now_iso as now_iso,
    write_json,
)
from .pool import WorkerPool
from .scheduler import ScheduleManager
from .services.lifecycle import LifecycleService
from .services.state import StateService
from .services.claims import QueueClaims
from .services.completions import CompletionService
from .services.devices import DeviceService
from .services.queues import QueueService
from .services.presets import PresetService
from .services.queue_edits import QueueEdits
from .services.controls import DeviceControls
from .services.schedules import ScheduleService
from .services.configs import ConfigService
from .services.history import HistoryService
from .services.common import QueueEditConflict as QueueEditConflict, logger


class ConsoleService(LifecycleService, StateService, QueueClaims, CompletionService,
                     DeviceService, QueueService, PresetService, QueueEdits, DeviceControls,
                     ScheduleService, ConfigService, HistoryService):
    """Thread-safe application layer behind HTTP and WebSocket transport."""

    def __init__(
        self,
        workspace_dir: Path | None = None,
        *,
        app_builder: Callable[..., Any] | None = None,
        idle_capture_fn: Callable[[DeviceConfig, Path], bytes] | None = None,
        idle_input_fn: IdleInputFn | None = None,
        discovery_runner: Callable[..., object] | None = None,
        toolkit_finder: Callable[[], Any] | None = None,
        clock: Callable[[], datetime] | None = None,
        start_scheduler: bool = True,
        scheduler_poll_seconds: float = 5.0,
    ) -> None:
        self.workspace_dir = (workspace_dir or Path.cwd()).resolve()
        self.server_boot_id = uuid4().hex
        self._devices_path = self.workspace_dir / '.maaplus/console/devices.json'
        self._queues_path = self.workspace_dir / '.maaplus/console/queues.json'
        self._queue_progress_path = self._queues_path.with_name('queue-progress.json')
        self._discovery_runner = discovery_runner
        self._toolkit_finder = toolkit_finder
        self._lock = threading.RLock()
        self._lifecycle_lock = threading.RLock()
        self._config_lock = threading.RLock()
        self._closed = False

        ensure_log_capture_installed()
        self.broadcaster = EventBroadcaster()
        self.log_store = DeviceLogStore(self.broadcaster)
        self.notifications = PushNotifications(self.workspace_dir, on_quiet_drop=self._report_quiet_push_drop)

        self._devices: dict[str, DeviceConfig] = {}
        self._queues: dict[str, list[QueueItem]] = {}
        self._manual_holds: dict[str, dict[str, Any]] = {}
        self._progress_generation = ''
        self._queue_progress: dict[str, dict[str, dict[str, Any]]] = {}
        self._presets: dict[str, QueuePreset] = {}
        self._plan_runs: dict[str, dict[str, Any]] = {}
        self._completions: dict[str, dict[str, Any]] = {}
        self._schedule_retry_counts: dict[str, int] = {}
        self._queued_notices: set[str] = set()
        self._digests_inflight: set[tuple[str, str, str]] = set()
        self._history_errors: set[str] = set()
        self._completion_dirty = False
        self._completion_save_failed = False
        self._renewal_save_failed = False
        self._probe_dispatch: dict[str, float] = {}
        self._account_turns: dict[str, dict[str, int]] = {}
        self._clock = clock or (lambda: datetime.now().astimezone())
        self.runtime_limits = RuntimeLimits(self.workspace_dir, self._clock)
        self._rng = random.Random()
        self.metrics_collector = None

        if ((self.workspace_dir / '.maaplus/runs').is_dir()
                or self._devices_path.with_name('history.db').is_file()):
            from .history import initialize_history_index
            try:
                initialize_history_index(self.workspace_dir)
            except (sqlite3.Error, OSError, ValueError):
                logger.warning('暂时无法初始化执行记录索引，后续读取时重试', exc_info=True)
        self._load_devices()
        self._load_and_recover_queues()

        self.pool = WorkerPool(
            workspace_dir=self.workspace_dir,
            log_store=self.log_store,
            broadcaster=self.broadcaster,
            pop_next_item=self._pop_next_pending,
            pending_delay=self._pending_delay,
            clock=self._clock,
            runtime_limits=self.runtime_limits,
            on_item_updated=self._handle_item_updated,
            on_item_finished=self._handle_item_finished,
            app_builder=app_builder,
            idle_capture_fn=idle_capture_fn,
            idle_input_fn=idle_input_fn,
            identity_resolver=self._resolve_worker_identity,
        )
        self.pool.sync_devices(list(self._devices.values()))
        from .cluster import ClusterBridge
        self.cluster = ClusterBridge(self)

        self.scheduler = ScheduleManager(
            self.workspace_dir,
            broadcaster=self.broadcaster,
            on_trigger=self._handle_schedule_trigger,
            clock=clock,
            is_delivered=self._occurrence_delivered,
            on_poll=self._poll_schedules,
            held_devices=self._maintenance_devices,
            account_turns=self._turns_snapshot,
        )
        self._drop_rules_of_removed_tasks()
        self._emit_missed_notices()
        self.cleanup = CleanupManager(self.workspace_dir, on_finished=self._publish_cleanup)
        from ..cloud_sync import CloudSync
        from ..remote_bot import RemoteBots
        from .audit_log import AuditLog
        from .remote_frames import RemoteFrames
        self.cloud_sync = CloudSync(self.workspace_dir, self.export_backup, self.import_backup)
        self.audit = AuditLog(self.workspace_dir)
        self.remote_frames = RemoteFrames(self)
        self.remote_bots = RemoteBots(self)
        self.health = HealthMonitor(self.workspace_dir, self._health_activity,
                                    collector=lambda: self.metrics_collector)
        self._drain_completions()
        if start_scheduler:
            self.scheduler.start_background(poll_seconds=scheduler_poll_seconds)
            self.cleanup.start_background()
            self.health.start()
            self.remote_bots.start()

    def close(self) -> None:
        with self._lifecycle_lock:
            self._closed = True
        try:
            self.remote_bots.close()
            self.cluster.close()
            self.health.close()
            self.cleanup.stop_background()
            self.scheduler.stop_background()
            self.cloud_sync.close()
            self.pool.close()
            self.notifications.close(flush=True)
        finally:
            if self.metrics_collector is not None:
                self.metrics_collector.close()

    def _resolve_worker_identity(self, device: DeviceConfig) -> str:
        identity = resolve_device_identity(device.serial, validate_adb_path(device.adb_path, self.workspace_dir),
                                           runner=self._discovery_runner)
        with self._lock:
            current = self._devices.get(device.id)
            if current and (current.serial, current.adb_path) == (device.serial, device.adb_path):
                if identity == device.serial and current.identity:
                    # A suspended emulator only exposes the saved ADB endpoint until it wakes.
                    return current.identity
                if current.identity != identity:
                    self._devices[device.id] = replace(current, identity=identity)
                    try:
                        self._save_devices_locked()
                    except OSError:
                        self._devices[device.id] = current
                        raise
        return identity

    def _save_devices_locked(self) -> None:
        write_json(self._devices_path, {'devices': [d.to_dict() for d in self._devices.values()]})

    def _save_queues_locked(self) -> dict[str, list[dict[str, Any]]]:
        queues = {dev_id: [item.to_dict() for item in items] for dev_id, items in self._queues.items()}
        generation = uuid4().hex
        retry_counts = self._schedule_retry_counts
        if retry_counts:
            # A preset's siblings can finish separately. Keep the shared count while any
            # item or retry from that normal occurrence is still outstanding.
            active = {item.occurrence_id or item.group_id or item.id
                      for items in self._queues.values() for item in items
                      if item.schedule_id and item.status not in TERMINAL_QUEUE_STATUSES}
            active.update(completion['entry']['occurrence_id'] for completion in self._completions.values()
                          if completion.get('retry') or completion.get('retry_failed_at'))
            retry_counts = {key: count for key, count in retry_counts.items() if key in active}
        payload = self._queues_payload_locked(queues, self._presets)
        payload.update(schedule_retry_counts=retry_counts, progress_generation=generation)
        write_json(self._queues_path, payload, compact=True)
        self._schedule_retry_counts = retry_counts
        # Only checkpoints written against this snapshot can be applied on restart.
        self._progress_generation = generation
        self._queue_progress = {}
        self._completion_dirty = False
        self._completion_save_failed = False
        return queues

    def _save_queue_progress_locked(self, device_id: str, item: QueueItem) -> None:
        items = {
            **self._queue_progress,
            device_id: {
                **self._queue_progress.get(device_id, {}),
                item.id: {'attempt_id': item.attempt_id, 'completed': item.completed,
                          'progress_target': item.progress_target, 'confirmed_challenge': item.confirmed_challenge,
                          'run_parameters': item.run_parameters},
            },
        }
        write_json(self._queue_progress_path, {'generation': self._progress_generation, 'items': items}, compact=True)
        self._queue_progress = items

    @serialized_lifecycle
    def add_device(self, payload: dict[str, Any]) -> dict[str, Any]:
        serial = str(payload.get('serial') or '').strip()
        if not serial:
            raise ValueError('设备 serial 不能为空')
        adb_path = str(payload.get('adb_path') or 'adb').strip() or 'adb'
        adb_path = validate_adb_path(adb_path, self.workspace_dir)
        resolve_config_path(str(payload.get('config_file') or 'config.toml'), self.workspace_dir)
        identity = resolve_device_identity(serial, adb_path, runner=self._discovery_runner)
        dev_id = str(payload.get('id') or '').strip() or new_id('dev')
        validate_device_id(dev_id)
        self._validate_device_booleans(payload)
        accounts = parse_accounts(payload.get('accounts', {}), self.workspace_dir)
        confirm_account_profiles({}, accounts, payload.get('confirm_account_switch'))
        with self._lock:
            if dev_id in self._devices:
                raise ValueError(f'设备 ID 已存在: {dev_id}')
            dev = DeviceConfig(
                id=dev_id,
                name=str(payload.get('name') or serial),
                serial=serial,
                adb_path=adb_path,
                config_file=str(payload.get('config_file') or 'config.toml'),
                accounts=accounts,
                daily_runtime_limit_minutes=runtime_limit(payload.get('daily_runtime_limit_minutes', 0)),
                enabled=bool(payload.get('enabled', True)),
                safe_mode=bool(payload.get('safe_mode', False)),
                identity=identity,
            )
            self._devices[dev.id] = dev
            had_queue = dev.id in self._queues
            self._queues.setdefault(dev.id, [])
            try:
                self._save_devices_locked()
                self._save_queues_locked()
            except BaseException:
                self._devices.pop(dev.id, None)
                if not had_queue:
                    self._queues.pop(dev.id, None)
                raise
            devices_copy = list(self._devices.values())
        self.pool.sync_devices(devices_copy)
        self.broadcaster.publish({'type': 'devices_updated'})
        return dev.to_dict()

    @serialized_lifecycle
    @serialized_config
    def update_device(self, device_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        from .hot_config import HARDWARE_FIELDS, busy_runs, same_account

        self._validate_device_booleans(payload)
        if 'clone_config' in payload and type(payload['clone_config']) is not bool:
            raise ValueError('复制配置必须是布尔值')
        if 'adb_path' in payload:
            payload = {**payload, 'adb_path': validate_adb_path(str(payload['adb_path']), self.workspace_dir)}
        if 'config_file' in payload:
            resolve_config_path(str(payload['config_file']), self.workspace_dir)
        # The lifecycle lock keeps this device from starting or changing meanwhile, so the
        # ADB identity query below does not need to hold the state lock.
        current = self._ensure_device(device_id)
        dev = replace(current)
        if 'daily_runtime_limit_minutes' in payload:
            dev.daily_runtime_limit_minutes = runtime_limit(payload['daily_runtime_limit_minutes'])
        if 'accounts' in payload:
            dev.accounts = parse_accounts(payload['accounts'], self.workspace_dir)
            confirm_account_profiles(current.accounts, dev.accounts, payload.get('confirm_account_switch'))
            # Keep queued work bound to the same account identity after edits.
            with self._lock:
                for row in self._queues.get(device_id, ()):
                    if row.status in TERMINAL_QUEUE_STATUSES or not row.account_id:
                        continue
                    old = current.accounts.get(row.account_id)
                    new = dev.accounts.get(row.account_id)
                    if old != new and not same_account(old, new):
                        raise ValueError('请先移除该账号的待运行任务，再修改登录资料')
        if 'name' in payload:
            dev.name = str(payload['name']).strip() or dev.name
        if 'serial' in payload:
            dev.serial = str(payload['serial']).strip()
            if not dev.serial:
                raise ValueError('设备 serial 不能为空')
        if 'adb_path' in payload:
            dev.adb_path = str(payload['adb_path']).strip() or 'adb'
        if 'config_file' in payload:
            dev.config_file = str(payload['config_file']).strip() or 'config.toml'
        if 'enabled' in payload:
            dev.enabled = bool(payload['enabled'])
        if 'safe_mode' in payload:
            dev.safe_mode = bool(payload['safe_mode'])
        active_item = next((item for device, item in busy_runs(self) if device.id == device_id), None)
        if active_item is not None:
            if any(getattr(current, field) != getattr(dev, field) for field in HARDWARE_FIELDS):
                raise ValueError('请先停止此模拟器的任务，再修改 ADB 地址、试运行限制或启用状态')
            active_account = active_item.get('account_id')
            if not active_account and dev.config_file != current.config_file:
                raise ValueError('当前任务使用设备默认配置，请等任务结束后再切换配置文件')
            if current.accounts.keys() != dev.accounts.keys():
                raise ValueError('请先停止此模拟器的任务，再新增或移除账号')
            for key, profile in dev.accounts.items():
                old = current.accounts[key]
                if not same_account(old, profile):
                    raise ValueError('请先停止此模拟器的任务，再修改账号登录资料')
                if (not active_account or key == active_account) and old.config_file != profile.config_file:
                    raise ValueError('请等当前账号任务结束后再切换它的配置文件')
        if (dev.serial, dev.adb_path) != (current.serial, current.adb_path):
            dev.identity = resolve_device_identity(dev.serial, dev.adb_path, runner=self._discovery_runner)
        if 'accounts' in payload or dev.identity != current.identity:
            for profile in dev.accounts.values():
                root = device_state_root(self.workspace_dir, dev.identity or dev.serial, profile.id)
                verify_account_binding(root, profile)
        with self._lock:
            if device_id not in self._devices:
                raise KeyError(f'Unknown device: {device_id}')
            # Fields the queue callbacks maintain may have moved during the ADB query.
            live = self._devices[device_id]
            dev = replace(dev, last_error=live.last_error, last_error_run_id=live.last_error_run_id,
                          last_error_task=live.last_error_task, queue_loop=live.queue_loop)
            cloned = None
            if payload.get('clone_config'):
                target = resolve_config_path(dev.config_file, self.workspace_dir)
                source = resolve_config_path(current.config_file, self.workspace_dir)
                if target == source:
                    raise ValueError('请为副本指定新的配置文件名')
                raw = read_config_view(source, fallback_dir=self.workspace_dir)['raw_toml']
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    handle = target.open('xb')
                except FileExistsError as exc:
                    raise ValueError('目标配置文件已存在，请换一个名称或取消复制') from exc
                try:
                    with handle:
                        handle.write(raw.encode('utf-8'))
                except BaseException:
                    target.unlink(missing_ok=True)
                    raise
                cloned = target
            self._devices[device_id] = dev
            try:
                self._save_devices_locked()
            except BaseException:
                self._devices[device_id] = live
                if cloned:
                    cloned.unlink(missing_ok=True)
                raise
            devices_copy = list(self._devices.values())
            result = {**dev.to_dict(), 'hot_reload': active_item is not None}
            self._refresh_schedule_retries_locked()
        self.pool.sync_devices(devices_copy)
        self.broadcaster.publish({'type': 'devices_updated'})
        return result

    def list_history(self, *, limit: int = 100, offset: int = 0, task: str = '', device_id: str = '') -> list[dict[str, Any]]:
        return scan_run_history(self.workspace_dir, limit=limit, offset=offset, task=task, device_id=device_id)

    def list_anomalies(self, *, days, device_id=''):
        from .history_index import anomaly_counts
        if device_id:
            self._ensure_device(device_id)
        scan_run_history(self.workspace_dir, limit=0, include_failures=False)
        return anomaly_counts(self.workspace_dir, device=device_id, since=(self._clock()-timedelta(days=days)).timestamp())
