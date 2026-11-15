"""Pure domain service coordinating devices, queues, presets, workers, schedules, and logs."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from dataclasses import replace
import threading
from typing import Any, Callable

from ..bootstrap import ROOT, resolve_device_identity
from ..settings import Settings
from ..tasks import ACTIVITY_KEYS, ALL_TASKS, find_task
from .config_store import (
    create_config_from_example,
    read_config_view,
    resolve_config_path,
    save_form_patch,
    save_raw_toml,
    validate_toml_text,
    dump_toml,
    _deep_merge,
    tomllib,
)
from .ui_config import load_ui_config, save_ui_config as persist_ui_config
from .cleanup import CleanupManager
from .paths import validate_adb_path, validate_device_id
from .state_paths import device_state_root
from .synchronization import serialized_lifecycle, serialized_config
from .task_info import get_task_info
from .task_settings import NON_BATTLE_ONCE_KEYS
from .timeline import build_timeline
from .discovery import discover_devices
from .history import append_queue_history, resolve_failure_asset, scan_run_history
from .logs import (
    DeviceLogStore,
    EventBroadcaster,
    ensure_log_capture_installed,
)
from .models import (
    DeviceConfig,
    FosterScheduleConfig,
    QueueItem,
    QueuePreset,
    ScheduleRule,
    TERMINAL_QUEUE_STATUSES,
    new_id,
    now_iso,
    read_json,
    write_json,
)
from .pool import WorkerPool
from .scheduler import ScheduleManager, same_instant


DEFAULT_PRESETS = [
    {
        'id': 'preset-daily-oneclick',
        'name': '一键日常',
        'items': [
            {'task': 'daily', 'times': 1},
            {'task': 'foster', 'times': 1},
        ],
        'created_at': '',
    },
]


class ConsoleService:
    """Thread-safe application layer behind HTTP/WS transport."""

    def __init__(
        self,
        workspace_dir: Path | None = None,
        *,
        app_builder: Callable[..., Any] | None = None,
        idle_capture_fn: Callable[[DeviceConfig, Path], bytes] | None = None,
        discovery_runner: Callable[..., object] | None = None,
        toolkit_finder: Callable[[], Any] | None = None,
        clock: Callable[[], datetime] | None = None,
        start_scheduler: bool = True,
        scheduler_poll_seconds: float = 5.0,
    ) -> None:
        self.workspace_dir = (workspace_dir or Path.cwd()).resolve()
        self._devices_path = self.workspace_dir / '.maaplus/console/devices.json'
        self._queues_path = self.workspace_dir / '.maaplus/console/queues.json'
        self._discovery_runner = discovery_runner
        self._toolkit_finder = toolkit_finder
        self._lock = threading.RLock()
        self._lifecycle_lock = threading.RLock()
        self._config_lock = threading.RLock()
        self._closed = False

        ensure_log_capture_installed()
        self.broadcaster = EventBroadcaster()
        self.log_store = DeviceLogStore(self.broadcaster)

        self._devices: dict[str, DeviceConfig] = {}
        self._queues: dict[str, list[QueueItem]] = {}
        self._presets: dict[str, QueuePreset] = {}

        self._load_devices()
        self._load_and_recover_queues()

        self.pool = WorkerPool(
            workspace_dir=self.workspace_dir,
            log_store=self.log_store,
            broadcaster=self.broadcaster,
            pop_next_item=self._pop_next_pending,
            on_item_updated=self._handle_item_updated,
            on_item_finished=self._handle_item_finished,
            app_builder=app_builder,
            idle_capture_fn=idle_capture_fn,
            identity_resolver=lambda device: resolve_device_identity(
                device.serial, validate_adb_path(device.adb_path, self.workspace_dir),
                runner=self._discovery_runner,
            ),
        )
        self.pool.sync_devices(list(self._devices.values()))

        self.scheduler = ScheduleManager(
            self.workspace_dir,
            broadcaster=self.broadcaster,
            on_trigger=self._handle_schedule_trigger,
            on_foster_trigger=self._handle_foster_trigger,
            clock=clock,
            foster_state_root=self._foster_state_root,
            is_delivered=self._occurrence_delivered,
        )
        self._emit_missed_notices()
        self.cleanup = CleanupManager(self.workspace_dir, on_finished=self._publish_cleanup)
        if start_scheduler:
            self.scheduler.start_background(poll_seconds=scheduler_poll_seconds)
            # Pre-parse past run traces (hundreds of MB after live tests) so the first 时间轴 /
            # 记录 request does not wait several seconds; results are cached by mtime and size.
            threading.Thread(target=self._warm_history_cache, name='console-history-warm',
                             daemon=True).start()
            self.cleanup.start_background()

    def _warm_history_cache(self) -> None:
        try:
            scan_run_history(self.workspace_dir, limit=None, include_failures=False)
        except Exception:
            pass

    def _publish_cleanup(self, result: dict[str, Any]) -> None:
        self.broadcaster.publish({'type': 'cleanup_finished',
                                  'result': {k: v for k, v in result.items() if k != 'actions'}})

    def close(self) -> None:
        with self._lifecycle_lock:
            self._closed = True
        self.cleanup.stop_background()
        self.scheduler.stop_background()
        self.pool.close()

    def _foster_state_root(self, device_id: str) -> Path | None:
        with self._lock:
            device = self._devices.get(device_id)
            return device_state_root(self.workspace_dir, device.identity or device.serial) if device else None

    def _emit_missed_notices(self) -> None:
        missed = self.scheduler.list_state().get('missed') or []
        for entry in missed:
            self.broadcaster.publish({'type': 'schedule_missed', **entry})

    def _load_devices(self) -> None:
        raw = read_json(self._devices_path, {'devices': []})
        with self._lock:
            self._devices = {}
            for item in raw.get('devices') or []:
                dev = DeviceConfig.from_dict(item)
                self._devices[dev.id] = dev

    def _save_devices_locked(self) -> None:
        write_json(self._devices_path, {'devices': [d.to_dict() for d in self._devices.values()]})

    def _load_and_recover_queues(self) -> None:
        raw = read_json(self._queues_path, {'queues': {}, 'presets': DEFAULT_PRESETS})
        recovered = False
        with self._lock:
            self._queues = {}
            for dev_id, raw_items in (raw.get('queues') or {}).items():
                parsed: list[QueueItem] = []
                for entry in raw_items or []:
                    item = QueueItem.from_dict(entry)
                    if item.status in ('running', 'paused'):
                        item.status = 'failed'
                        item.error = 'interrupted'
                        item.finished_at = item.finished_at or now_iso()
                        recovered = True
                        device = self._devices.get(dev_id)
                        append_queue_history(self.workspace_dir, {
                            **item.to_dict(), 'id': f'{item.id}-{item.attempt_id or "interrupted"}',
                            'queue_item_id': item.id, 'device_id': dev_id,
                            'device_name': device.name if device else dev_id,
                        })
                    parsed.append(item)
                self._queues[dev_id] = parsed

            self._presets = {}
            preset_rows = raw.get('presets')
            if preset_rows is None:
                preset_rows = DEFAULT_PRESETS
                recovered = True
            for p_raw in preset_rows:
                preset = QueuePreset.from_dict(p_raw)
                self._presets[preset.id] = preset

            if recovered or not self._queues_path.is_file():
                self._save_queues_locked()

    def _save_queues_locked(self) -> None:
        payload = {
            'queues': {dev_id: [item.to_dict() for item in items] for dev_id, items in self._queues.items()},
            'presets': [preset.to_dict() for preset in self._presets.values()],
        }
        write_json(self._queues_path, payload)

    def _pop_next_pending(self, device_id: str) -> QueueItem | None:
        with self._lock:
            items = self._queues.get(device_id, [])
            for item in items:
                if item.status == 'pending':
                    item.status = 'running'
                    item.attempt_id = new_id('attempt')
                    item.started_at = now_iso()
                    self._save_queues_locked()
                    return QueueItem.from_dict(item.to_dict())
        return None

    def _handle_item_updated(self, device_id: str, item: QueueItem) -> None:
        with self._lock:
            if not self._replace_item_locked(device_id, item):
                return
            self._save_queues_locked()
            snapshot = [q.to_dict() for q in self._queues.get(device_id, [])]
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})

    def _handle_item_finished(self, device_id: str, item: QueueItem) -> None:
        with self._lock:
            if not self._replace_item_locked(device_id, item):
                return
            device = self._devices.get(device_id)
            if device and item.status == 'failed' and item.error:
                device.last_error = item.error
                self._save_devices_locked()
            self._save_queues_locked()
            snapshot = [q.to_dict() for q in self._queues.get(device_id, [])]
        append_queue_history(
            self.workspace_dir,
            {
                **item.to_dict(),
                'id': f'{item.id}-{item.attempt_id}',
                'queue_item_id': item.id,
                'device_id': device_id,
                'device_name': device.name if device else device_id,
            },
        )
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        self.broadcaster.publish({
            'type': 'task_finished',
            'device_id': device_id,
            'device_name': device.name if device else device_id,
            'item': item.to_dict(),
        })

    def _replace_item_locked(self, device_id: str, item: QueueItem) -> bool:
        queue = self._queues.get(device_id, [])
        for index, old in enumerate(queue):
            if old.id == item.id:
                if old.attempt_id != item.attempt_id:
                    return False
                if old.status in TERMINAL_QUEUE_STATUSES and item.status not in TERMINAL_QUEUE_STATUSES:
                    return False
                queue[index] = QueueItem.from_dict(item.to_dict())
                return True
        return False

    # --- Task Catalog ---

    def list_tasks(self) -> list[dict[str, Any]]:
        defaults = Settings()
        catalog: list[dict[str, Any]] = []
        for spec in ALL_TASKS:
            sec = getattr(defaults, spec.key, None)
            takes_times = hasattr(sec, 'times')
            if spec.key in NON_BATTLE_ONCE_KEYS:
                category = 'routine'
                takes_times = False
            elif spec.key in ACTIVITY_KEYS:
                category = 'activity'
            else:
                category = 'battle'
            catalog.append({
                'key': spec.key,
                'name': spec.name,
                'scene': spec.scene.value,
                'start_hint': spec.scene.value,
                'enabled_by_default': spec.enabled_by_default,
                'takes_times': takes_times,
                'category': category,
                **get_task_info(spec.key),
            })
        return catalog

    # --- Devices & Discovery ---

    def discover(self, *, adb_path: str = 'adb') -> list[dict[str, Any]]:
        adb_path = validate_adb_path(adb_path, self.workspace_dir)
        groups = discover_devices(
            adb_path=adb_path,
            toolkit_finder=self._toolkit_finder,
            runner=self._discovery_runner,
            include_toolkit=False,
        )
        return [{**group.to_dict(), 'adb_path': adb_path} for group in groups]

    def list_devices(self) -> list[dict[str, Any]]:
        worker_snaps = self.pool.all_snapshots()
        sched_state = self.scheduler.list_state()
        rules_by_dev: dict[str, list[str]] = {}
        for rule in sched_state['rules']:
            if rule.get('enabled') and rule.get('next_run_at'):
                rules_by_dev.setdefault(rule['device_id'], []).append(rule['next_run_at'])
        foster = sched_state['foster']
        if foster['auto_refoster'] and foster['next_due_at'] and not same_instant(foster['last_triggered_due'], foster['next_due_at']):
            rules_by_dev.setdefault(foster['device_id'], []).append(foster['next_due_at'])
        with self._lock:
            output: list[dict[str, Any]] = []
            for dev in self._devices.values():
                worker = worker_snaps.get(dev.id, {})
                queue_items = self._queues.get(dev.id, [])
                pending_count = sum(1 for item in queue_items if item.status == 'pending')
                next_runs = sorted(rules_by_dev.get(dev.id, ()))
                output.append({
                    **dev.to_dict(),
                    'worker': worker,
                    'queue_length': len(queue_items),
                    'pending_count': pending_count,
                    'next_schedule_at': next_runs[0] if next_runs else '',
                })
            return output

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
        with self._lock:
            if dev_id in self._devices:
                raise ValueError(f'设备 ID 已存在: {dev_id}')
            dev = DeviceConfig(
                id=dev_id,
                name=str(payload.get('name') or serial),
                serial=serial,
                adb_path=adb_path,
                config_file=str(payload.get('config_file') or 'config.toml'),
                enabled=bool(payload.get('enabled', True)),
                safe_mode=bool(payload.get('safe_mode', False)),
                identity=identity,
            )
            self._devices[dev.id] = dev
            self._queues.setdefault(dev.id, [])
            self._save_devices_locked()
            self._save_queues_locked()
            devices_copy = list(self._devices.values())
        self.pool.sync_devices(devices_copy)
        self.broadcaster.publish({'type': 'devices_updated'})
        return dev.to_dict()

    @serialized_lifecycle
    def update_device(self, device_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._validate_device_booleans(payload)
        if self.pool.get(device_id).status_snapshot()['state'] not in ('idle', 'error'):
            raise ValueError('Stop the device before changing its configuration')
        if 'adb_path' in payload:
            payload = {**payload, 'adb_path': validate_adb_path(str(payload['adb_path']), self.workspace_dir)}
        if 'config_file' in payload:
            resolve_config_path(str(payload['config_file']), self.workspace_dir)
        with self._lock:
            dev = self._devices.get(device_id)
            if dev is None:
                raise KeyError(f'Unknown device: {device_id}')
            dev = replace(dev)
            if 'name' in payload:
                dev.name = str(payload['name']).strip() or dev.name
            if 'serial' in payload:
                new_serial = str(payload['serial']).strip()
                if not new_serial:
                    raise ValueError('设备 serial 不能为空')
                if new_serial != dev.serial:
                    dev.identity = resolve_device_identity(
                        new_serial, str(payload.get('adb_path') or dev.adb_path), runner=self._discovery_runner,
                    )
                dev.serial = new_serial
            if 'adb_path' in payload:
                dev.adb_path = str(payload['adb_path']).strip() or 'adb'
            if 'config_file' in payload:
                dev.config_file = str(payload['config_file']).strip() or 'config.toml'
            if 'enabled' in payload:
                dev.enabled = bool(payload['enabled'])
            if 'safe_mode' in payload:
                dev.safe_mode = bool(payload['safe_mode'])
            if 'adb_path' in payload:
                dev.identity = resolve_device_identity(dev.serial, dev.adb_path, runner=self._discovery_runner)
            self._devices[device_id] = dev
            self._save_devices_locked()
            devices_copy = list(self._devices.values())
            result = dev.to_dict()
        self.pool.sync_devices(devices_copy)
        self.broadcaster.publish({'type': 'devices_updated'})
        return result

    @staticmethod
    def _validate_device_booleans(payload: dict[str, Any]) -> None:
        for name in ('enabled', 'safe_mode'):
            if name in payload and type(payload[name]) is not bool:
                raise ValueError(f'{name} must be boolean')

    @serialized_lifecycle
    def delete_device(self, device_id: str) -> None:
        worker = self.pool.get(device_id)
        if worker.status_snapshot()['state'] != 'idle':
            raise ValueError('设备正在运行中，请先停止后再删除')
        with self._lock:
            self._devices.pop(device_id, None)
            self._queues.pop(device_id, None)
            self._save_devices_locked()
            self._save_queues_locked()
            devices_copy = list(self._devices.values())
        self.pool.sync_devices(devices_copy)
        self.broadcaster.publish({'type': 'devices_updated'})

    # --- Queue & Presets ---

    def _ensure_device(self, device_id: str) -> DeviceConfig:
        with self._lock:
            dev = self._devices.get(device_id)
        if dev is None:
            raise KeyError(f'Unknown device: {device_id}')
        return dev

    def get_queue(self, device_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            return [item.to_dict() for item in self._queues.get(device_id, [])]

    def enqueue(
        self,
        device_id: str,
        *,
        task: str,
        times: int | None = None,
        options: dict[str, Any] | None = None,
        schedule_id: str = '',
        occurrence_id: str = '',
    ) -> dict[str, Any]:
        added = self.enqueue_batch(
            device_id, [{'task': task, 'times': times, 'options': options}],
            schedule_id=schedule_id, occurrence_id=occurrence_id,
        )
        return added[0] if added else {}

    def enqueue_batch(
        self,
        device_id: str,
        entries: list[dict[str, Any]],
        *,
        schedule_id: str = '',
        occurrence_id: str = '',
    ) -> list[dict[str, Any]]:
        """Validate everything, then add all items with one save: all of the batch or none.

        With an occurrence_id (a schedule firing), a batch already in the queue is not added
        again; the call returns an empty list.
        """
        self._ensure_device(device_id)
        items: list[QueueItem] = []
        for entry in entries:
            task, times, options = entry['task'], entry.get('times'), entry.get('options')
            spec = find_task(task)
            if spec is None:
                raise ValueError(f'未知任务: {task}')
            if times is not None and (type(times) is not int or times < 1):
                raise ValueError('times 必须 >= 1')
            if options:
                raise ValueError('Task options are not supported; use the validated config editor')
            items.append(QueueItem(
                id=new_id('q'),
                task=spec.key,
                task_name=spec.name,
                times=int(times) if times is not None else None,
                options={},
                status='pending',
                created_at=now_iso(),
                schedule_id=schedule_id,
                occurrence_id=occurrence_id,
            ))
        with self._lock:
            if occurrence_id and any(item.occurrence_id == occurrence_id
                                     for queue in self._queues.values() for item in queue):
                return []
            queue = self._queues.setdefault(device_id, [])
            queue.extend(items)
            try:
                self._save_queues_locked()
            except BaseException:
                del queue[len(queue) - len(items):]
                raise
            snapshot = [q.to_dict() for q in queue]
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return [item.to_dict() for item in items]

    def remove_queue_item(self, device_id: str, item_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            queue = self._queues.get(device_id, [])
            target = next((item for item in queue if item.id == item_id), None)
            if target is None:
                raise KeyError(f'Unknown queue item: {item_id}')
            if target.status in ('running', 'paused'):
                raise ValueError('运行中或已暂停的任务请先停止或跳过')
            self._queues[device_id] = [item for item in queue if item.id != item_id]
            self._save_queues_locked()
            snapshot = [q.to_dict() for q in self._queues[device_id]]
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def reorder_queue(self, device_id: str, ordered_ids: list[str]) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            queue = self._queues.get(device_id, [])
            by_id = {item.id: item for item in queue}
            active = [item for item in queue if item.status in ('running', 'paused')]
            active_ids = {item.id for item in active}
            reordered: list[QueueItem] = list(active)
            seen = set(active_ids)
            for item_id in ordered_ids:
                item = by_id.get(item_id)
                if item is not None and item.id not in seen:
                    reordered.append(item)
                    seen.add(item.id)
            for item in queue:
                if item.id not in seen:
                    reordered.append(item)
            self._queues[device_id] = reordered
            self._save_queues_locked()
            snapshot = [q.to_dict() for q in reordered]
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def clear_queue(self, device_id: str, *, only_finished: bool = False) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            queue = self._queues.get(device_id, [])
            if only_finished:
                kept = [item for item in queue if item.status not in TERMINAL_QUEUE_STATUSES]
            else:
                kept = [item for item in queue if item.status in ('running', 'paused')]
            self._queues[device_id] = kept
            self._save_queues_locked()
            snapshot = [q.to_dict() for q in kept]
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def retry_queue_item(self, device_id: str, item_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            queue = self._queues.get(device_id, [])
            target = next((item for item in queue if item.id == item_id), None)
            if target is None:
                raise KeyError(f'Unknown queue item: {item_id}')
            if target.status in ('running', 'paused'):
                raise ValueError('运行中或已暂停的任务无法重试')
            target.status = 'pending'
            target.attempt_id = ''
            target.run_id = ''
            target.completed = 0
            target.result = None
            target.error = ''
            target.report_path = ''
            target.started_at = ''
            target.finished_at = ''
            self._save_queues_locked()
            snapshot = [q.to_dict() for q in queue]
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def list_presets(self) -> list[dict[str, Any]]:
        with self._lock:
            return [preset.to_dict() for preset in self._presets.values()]

    def save_preset(self, name: str, items: list[dict[str, Any]], *, preset_id: str = '') -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError('预设名称不能为空')
        normalized_items: list[dict[str, Any]] = []
        for entry in items:
            spec = find_task(str(entry.get('task') or ''))
            if spec is None:
                raise ValueError(f'预设包含未知任务: {entry.get("task")}')
            raw_times = entry.get('times')
            if raw_times is not None and (type(raw_times) is not int or raw_times < 1):
                raise ValueError('Preset times must be a positive integer')
            if entry.get('options'):
                raise ValueError('Task options are not supported; use the validated config editor')
            normalized_items.append({
                'task': spec.key,
                'times': int(raw_times) if raw_times is not None else None,
                'options': dict(entry.get('options') or {}),
            })
        pid = preset_id.strip() or new_id('preset')
        preset = QueuePreset(id=pid, name=clean_name, items=normalized_items, created_at=now_iso())
        with self._lock:
            self._presets[preset.id] = preset
            self._save_queues_locked()
        return preset.to_dict()

    def delete_preset(self, preset_id: str) -> None:
        with self._lock:
            if preset_id not in self._presets:
                raise KeyError(f'Unknown preset: {preset_id}')
            del self._presets[preset_id]
            self._save_queues_locked()

    def apply_preset(self, device_id: str, preset_id: str, *, occurrence_id: str = '') -> list[dict[str, Any]]:
        with self._lock:
            preset = self._presets.get(preset_id)
            if preset is None:
                raise KeyError(f'Unknown preset: {preset_id}')
            items = list(preset.items)
        return self.enqueue_batch(device_id, items, occurrence_id=occurrence_id)

    # --- Controls & Screenshots ---

    def _has_pending(self, device_id: str) -> bool:
        with self._lock:
            return any(item.status == 'pending' for item in self._queues.get(device_id, ()))

    @serialized_lifecycle
    def start_device(self, device_id: str) -> dict[str, Any]:
        self._ensure_device(device_id)
        worker = self.pool.get(device_id)
        worker.start()
        return worker.status_snapshot()

    def pause_device(self, device_id: str) -> dict[str, Any]:
        self._ensure_device(device_id)
        worker = self.pool.get(device_id)
        worker.pause()
        return worker.status_snapshot()

    def resume_device(self, device_id: str) -> dict[str, Any]:
        self._ensure_device(device_id)
        worker = self.pool.get(device_id)
        worker.resume()
        return worker.status_snapshot()

    def stop_device(self, device_id: str, *, wait: bool = False) -> dict[str, Any]:
        self._ensure_device(device_id)
        worker = self.pool.get(device_id)
        worker.stop(wait=wait)
        return worker.status_snapshot()

    def skip_device(self, device_id: str) -> dict[str, Any]:
        self._ensure_device(device_id)
        worker = self.pool.get(device_id)
        if worker.skip_current():
            return {'skipped': True, 'mode': 'active'}
        with self._lock:
            queue = self._queues.get(device_id, [])
            for item in queue:
                if item.status == 'pending':
                    item.status = 'skipped'
                    item.error = 'skipped by user'
                    item.finished_at = now_iso()
                    self._save_queues_locked()
                    snapshot = [q.to_dict() for q in queue]
                    self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
                    return {'skipped': True, 'mode': 'pending', 'item': item.to_dict()}
        return {'skipped': False, 'mode': 'empty'}

    @serialized_lifecycle
    def start_all(self) -> list[str]:
        with self._lock:
            devices = list(self._devices.values())
        return self.pool.start_all(devices, self._has_pending)

    def pause_all(self) -> None:
        self.pool.pause_all()

    def resume_all(self) -> None:
        self.pool.resume_all()

    def stop_all(self, *, wait: bool = False) -> None:
        self.pool.stop_all(wait=wait)

    def skip_all(self) -> list[dict[str, Any]]:
        with self._lock:
            ids = list(self._devices)
        return [self.skip_device(device_id) for device_id in ids]

    def capture_screenshot(self, device_id: str) -> dict[str, Any]:
        self._ensure_device(device_id)
        return self.pool.get(device_id).capture_screenshot()

    def get_screenshot_png(self, device_id: str) -> tuple[bytes | None, str]:
        self._ensure_device(device_id)
        return self.pool.get(device_id).cached_screenshot()

    # --- Schedules & Foster ---

    def _occurrence_delivered(self, occurrence_id: str) -> bool:
        with self._lock:
            return any(item.occurrence_id == occurrence_id
                       for queue in self._queues.values() for item in queue)

    def _handle_schedule_trigger(self, rule: ScheduleRule, occurrence_id: str = '') -> None:
        if rule.target_type == 'preset':
            self.apply_preset(rule.device_id, rule.target_key, occurrence_id=occurrence_id)
        else:
            self.enqueue(
                rule.device_id,
                task=rule.target_key,
                times=rule.times,
                options=rule.options,
                schedule_id=rule.id,
                occurrence_id=occurrence_id,
            )
        if rule.auto_start:
            self.start_device(rule.device_id)

    def _handle_foster_trigger(self, foster_cfg: FosterScheduleConfig, due_iso: str, occurrence_id: str = '') -> None:
        self.enqueue(foster_cfg.device_id, task='foster', times=1, schedule_id='foster',
                     occurrence_id=occurrence_id)
        if foster_cfg.auto_start:
            self.start_device(foster_cfg.device_id)

    def list_schedules(self) -> dict[str, Any]:
        return self.scheduler.list_state()

    def get_timeline(self, *, device_id: str = 'all', hours: int = 24) -> dict[str, Any]:
        return build_timeline(self, device_id=device_id, hours=hours)

    def upsert_schedule(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._ensure_device(str(payload.get('device_id') or ''))
        for name in ('enabled', 'auto_start'):
            if name in payload and type(payload[name]) is not bool:
                raise ValueError(f'{name} must be boolean')
        if payload.get('times') is not None and (type(payload['times']) is not int or payload['times'] < 1):
            raise ValueError('Schedule times must be a positive integer')
        if payload.get('options'):
            raise ValueError('Task options are not supported; use the validated config editor')
        rule_id = str(payload.get('id') or '').strip() or new_id('sched')
        rule = ScheduleRule.from_dict({**payload, 'id': rule_id})
        if rule.target_type == 'preset':
            with self._lock:
                if rule.target_key not in self._presets:
                    raise ValueError(f'未知预设: {rule.target_key}')
        elif find_task(rule.target_key) is None:
            raise ValueError(f'未知任务: {rule.target_key}')
        saved = self.scheduler.upsert_rule(rule)
        return saved.to_dict()

    def delete_schedule(self, rule_id: str) -> None:
        self.scheduler.delete_rule(rule_id)

    def update_foster_schedule(self, *, auto_refoster: bool, device_id: str, auto_start: bool = True) -> dict[str, Any]:
        if device_id:
            self._ensure_device(device_id)
        return self.scheduler.update_foster(
            auto_refoster=auto_refoster,
            device_id=device_id,
            auto_start=auto_start,
        )

    def clear_missed_schedules(self) -> None:
        self.scheduler.clear_missed()

    # --- Config Editor ---

    def _config_path_for(self, *, device_id: str = '', config_file: str = '') -> Path:
        if device_id:
            dev = self._ensure_device(device_id)
            target = config_file or dev.config_file
        else:
            target = config_file or 'config.toml'
        return resolve_config_path(target, self.workspace_dir)

    def get_config(self, *, device_id: str = '', config_file: str = '') -> dict[str, Any]:
        path = self._config_path_for(device_id=device_id, config_file=config_file)
        return read_config_view(path, fallback_dir=self.workspace_dir or ROOT)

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
        path = self._config_path_for(device_id=device_id, config_file=config_file)
        if raw_toml is None:
            view = read_config_view(path, fallback_dir=self.workspace_dir)
            raw_toml = dump_toml(_deep_merge(tomllib.loads(view['raw_toml']), patch or {}))
        settings = validate_toml_text(raw_toml, path)
        validate_adb_path(settings.device.adb_path, self.workspace_dir)
        return save_raw_toml(path, raw_toml, confirmed=confirmed)

    @serialized_config
    def create_config_from_example(self, *, config_file: str = 'config.toml') -> dict[str, Any]:
        target = config_file or 'config.toml'
        path = resolve_config_path(target, self.workspace_dir)
        return create_config_from_example(path, fallback_dir=self.workspace_dir or ROOT)

    def get_ui_config(self) -> dict[str, Any]:
        return load_ui_config(self.workspace_dir)

    @serialized_config
    def save_ui_config(self, payload: Any) -> dict[str, Any]:
        saved = persist_ui_config(self.workspace_dir, payload)
        self.broadcaster.publish({'type': 'ui_config_updated', 'ui_config': saved})
        return saved

    # --- History & Logs ---

    def list_history(self, *, limit: int = 100, task: str = '', device_id: str = '') -> list[dict[str, Any]]:
        return scan_run_history(self.workspace_dir, limit=limit, task=task, device_id=device_id)

    def get_failure_asset(self, run_id: str, rel_path: str) -> Path:
        return resolve_failure_asset(self.workspace_dir, run_id, rel_path)

    def query_logs(self, device_id: str, **filters: Any) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        return self.log_store.query(device_id, **filters)

    def export_logs(self, device_id: str, **filters: Any) -> str:
        self._ensure_device(device_id)
        return self.log_store.export_text(device_id, **filters)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            queues = {device_id: [item.to_dict() for item in queue] for device_id, queue in self._queues.items()}
        return {
            'tasks': self.list_tasks(),
            'devices': self.list_devices(),
            'presets': self.list_presets(),
            'schedules': self.list_schedules(),
            'queues': queues,
        }
