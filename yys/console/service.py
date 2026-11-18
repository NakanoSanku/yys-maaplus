"""Pure domain service coordinating devices, queues, presets, workers, schedules, and logs."""
from __future__ import annotations

from copy import deepcopy

from datetime import datetime
from pathlib import Path
from dataclasses import replace
from functools import partial
import logging
import random
import threading
from typing import Any, Callable
from uuid import uuid4

from ..bootstrap import ROOT, resolve_device_identity
from ..notifications import PushError, PushNotifications, TaskNotice, missing_barrier_card_types
from ..persistence import device_state_root
from ..settings import BARRIER_CARD_TYPES, Settings
from ..tasks import ACTIVITY_KEYS, ALL_TASKS, NON_BATTLE_ONCE_KEYS, find_task, validate_task_options, validate_task_times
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
from .worker import serialized_lifecycle, serialized_config
from .task_info import get_task_info
from .discovery import discover_devices
from .history import append_queue_history, load_archived_run_logs, load_queue_history, resolve_failure_image, scan_run_history
from .logs import (
    DeviceLogStore,
    EventBroadcaster,
    ensure_log_capture_installed,
    filter_log_entries,
    format_log_text,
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
from . import plans
from .pool import WorkerPool
from .scheduler import ScheduleManager, same_instant


# The first default preset wrapped the opaque composite task; it is replaced by the seeded plans.
LEGACY_DEFAULT_PRESET = ('preset-daily-oneclick', [('daily', 1), ('foster', 1)])
DEFAULT_PRESETS: list[dict[str, Any]] = []
logger = logging.getLogger(__name__)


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
        self.notifications = PushNotifications(self.workspace_dir)

        self._devices: dict[str, DeviceConfig] = {}
        self._queues: dict[str, list[QueueItem]] = {}
        self._progress_generation = ''
        self._queue_progress: dict[str, dict[str, dict[str, Any]]] = {}
        self._presets: dict[str, QueuePreset] = {}
        self._plan_runs: dict[str, dict[str, Any]] = {}
        self._plans_seeded = False
        self._completions: dict[str, dict[str, Any]] = {}
        self._queued_notices: set[str] = set()
        self._history_errors: set[str] = set()
        self._completion_dirty = False
        self._completion_save_failed = False
        self._clock = clock or (lambda: datetime.now().astimezone())
        self._rng = random.Random()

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
            identity_resolver=self._resolve_worker_identity,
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
            on_poll=self._drain_completions,
        )
        self._emit_missed_notices()
        self.cleanup = CleanupManager(self.workspace_dir, on_finished=self._publish_cleanup)
        self._drain_completions()
        if start_scheduler:
            self.scheduler.start_background(poll_seconds=scheduler_poll_seconds)
            self.cleanup.start_background()

    def _publish_cleanup(self, result: dict[str, Any]) -> None:
        self.broadcaster.publish({'type': 'cleanup_finished',
                                  'result': {k: v for k, v in result.items() if k != 'actions'}})

    def close(self) -> None:
        with self._lifecycle_lock:
            self._closed = True
        self.cleanup.stop_background()
        self.scheduler.stop_background()
        self.pool.close()
        self.notifications.close()

    def _foster_state_root(self, device_id: str) -> Path | None:
        with self._lock:
            device = self._devices.get(device_id)
            identity = (device.identity or device.serial) if device else ''
            return device_state_root(self.workspace_dir, identity) if identity else None

    def _resolve_worker_identity(self, device: DeviceConfig) -> str:
        identity = resolve_device_identity(device.serial, validate_adb_path(device.adb_path, self.workspace_dir),
                                           runner=self._discovery_runner)
        with self._lock:
            current = self._devices.get(device.id)
            if (current and current.serial == device.serial and current.adb_path == device.adb_path
                    and current.identity != identity):
                self._devices[device.id] = replace(current, identity=identity)
                try:
                    self._save_devices_locked()
                except OSError:
                    self._devices[device.id] = current
                    raise
        return identity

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
        interrupted: list[tuple[str, QueueItem]] = []
        with self._lock:
            self._progress_generation = str(raw.get('progress_generation') or '')
            progress = self._read_queue_progress(self._progress_generation)
            self._completions = dict(raw.get('completions') or {})
            for completion in self._completions.values():
                if completion['sending']:
                    self._mark_push_unknown(completion)
                    entry = completion['entry']
                    self._report_push_error(entry, '上次发送中断，受理状态未知')
                    recovered = True

            known_history = None
            if 'completions' not in raw:
                # Earlier versions could commit the queue before writing its history.
                try:
                    known_history = {row.get('id') for row in load_queue_history(self.workspace_dir)}
                except (OSError, ValueError):
                    known_history = set()
            self._queues = {}
            for dev_id, raw_items in (raw.get('queues') or {}).items():
                device_progress = progress.get(dev_id)
                if not isinstance(device_progress, dict):
                    device_progress = {}
                parsed: list[QueueItem] = []
                for entry in raw_items or []:
                    saved = device_progress.get(entry.get('id'))
                    if (isinstance(saved, dict) and entry.get('status') in ('running', 'paused')
                            and entry.get('attempt_id') and saved.get('attempt_id') == entry['attempt_id']
                            and type(saved.get('completed')) is int
                            and 'progress_target' in saved
                            and (saved['progress_target'] is None or type(saved['progress_target']) is int)):
                        entry = {**entry, 'completed': saved['completed'], 'progress_target': saved['progress_target']}
                    item = QueueItem.from_dict(entry)
                    if item.status in ('running', 'paused'):
                        item.status = 'failed'
                        item.error = 'interrupted'
                        item.finished_at = item.finished_at or now_iso()
                        recovered = True
                        interrupted.append((dev_id, item))
                        self._record_completion_locked(dev_id, item, notify=False)
                    elif (known_history is not None and item.attempt_id and item.status in TERMINAL_QUEUE_STATUSES
                          and f'{item.id}-{item.attempt_id}' not in known_history):
                        self._record_completion_locked(dev_id, item, notify=False)
                        recovered = True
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
            self._plan_runs = {str(k): dict(v) for k, v in (raw.get('plan_runs') or {}).items()}
            # A plan task cut off by a restart ends its loop like any failure would; runs whose
            # tasks are all gone from the queues can never advance again.
            for dev_id, item in interrupted:
                note = self._advance_plan_locked(dev_id, item)
                if note:
                    self.log_store.append(dev_id, level=note[0], logger_name='yys.console', kind='step',
                                          event='plan.round', task=note[1], message=note[2])
            live_groups = {q.group_id for queue in self._queues.values() for q in queue if q.group_id}
            for group_id in [g for g in self._plan_runs if g not in live_groups]:
                del self._plan_runs[group_id]
                recovered = True
            self._plans_seeded = bool(raw.get('plans_seeded'))
            if not self._plans_seeded:
                legacy_id, legacy_items = LEGACY_DEFAULT_PRESET
                legacy = self._presets.get(legacy_id)
                if legacy and [(i.get('task'), i.get('times')) for i in legacy.items] == legacy_items:
                    del self._presets[legacy_id]
                for row in plans.seed_plans(self._seed_settings()):
                    self._presets.setdefault(row['id'], QueuePreset.from_dict(row))
                self._plans_seeded = True
                recovered = True

            if recovered or not self._queues_path.is_file():
                self._save_queues_locked()

    def _read_queue_progress(self, generation: str) -> dict[str, Any]:
        if not generation:
            return {}
        try:
            saved = read_json(self._queue_progress_path, {})
        except (OSError, ValueError):
            logger.warning('无法读取队列进度检查点', exc_info=True)
            return {}
        if isinstance(saved, dict) and saved.get('generation') == generation and isinstance(saved.get('items'), dict):
            return saved['items']
        return {}

    def _save_queues_locked(self) -> dict[str, list[dict[str, Any]]]:
        queues = {dev_id: [item.to_dict() for item in items] for dev_id, items in self._queues.items()}
        generation = uuid4().hex
        payload = {
            'queues': queues,
            'presets': [preset.to_dict() for preset in self._presets.values()],
            'plan_runs': self._plan_runs,
            'plans_seeded': self._plans_seeded,
            'completions': self._completions,
            'progress_generation': generation,
        }
        write_json(self._queues_path, payload, compact=True)
        # Only checkpoints written against this snapshot can be applied on restart.
        self._progress_generation = generation
        self._queue_progress = {}
        self._completion_dirty = False
        self._completion_save_failed = False
        return queues

    def _seed_settings(self) -> Settings:
        """The first device's configuration decides what the seeded plans contain."""
        for device in self._devices.values():
            try:
                path = resolve_config_path(device.config_file, self.workspace_dir)
                return validate_toml_text(path.read_text(encoding='utf-8-sig'), path)
            except (OSError, ValueError):
                continue
        return Settings()

    def _pop_next_pending(self, device_id: str) -> QueueItem | None:
        with self._lock:
            for index, item in enumerate(self._queues.get(device_id, [])):
                if item.status == 'pending':
                    return self._claim_item_locked(device_id, index, run_id=uuid4().hex)
        return None

    def _claim_item_locked(self, device_id: str, index: int, *, run_id: str) -> QueueItem:
        items = self._queues[device_id]
        previous = items[index]
        items[index] = replace(previous, status='running', attempt_id=new_id('attempt'), started_at=now_iso(),
                               run_id=run_id)
        try:
            snapshot = self._save_queues_locked()[device_id]
        except BaseException:
            items[index] = previous
            raise
        claimed = QueueItem.from_dict(deepcopy(snapshot[index]))
        # Enqueue the update while locked so later queue writes are published in order.
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return claimed

    def _save_queue_progress_locked(self, device_id: str, item: QueueItem) -> None:
        items = {
            **self._queue_progress,
            device_id: {
                **self._queue_progress.get(device_id, {}),
                item.id: {'attempt_id': item.attempt_id, 'completed': item.completed,
                          'progress_target': item.progress_target},
            },
        }
        write_json(self._queue_progress_path, {'generation': self._progress_generation, 'items': items}, compact=True)
        self._queue_progress = items

    def _handle_item_updated(self, device_id: str, item: QueueItem, progress_in_state: bool = False) -> None:
        if item.status in TERMINAL_QUEUE_STATUSES:
            return  # Terminal outcomes are committed by the finished callback.
        with self._lock:
            replaced = self._replace_item_locked(device_id, item)
            if replaced is None:
                return
            index, previous = replaced
            queue = self._queues[device_id]
            current = queue[index]
            if current == previous:
                queue[index] = previous
                if self._completion_dirty:
                    self._save_queues_locked()
                return
            progress_only = (
                bool(self._progress_generation and current.attempt_id)
                and not self._completion_dirty and current.status in ('running', 'paused')
                and replace(current, completed=previous.completed, progress_target=previous.progress_target) == previous
            )
            snapshot = None
            try:
                if progress_only:
                    self._save_queue_progress_locked(device_id, current)
                else:
                    snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                queue[index] = previous
                raise
            legacy_progress_only = progress_only and progress_in_state
            if legacy_progress_only and not self.broadcaster.needs_full_progress(device_id):
                return
            if snapshot is None:
                snapshot = [q.to_dict() for q in queue]
            event = {'type': 'queue_updated', 'device_id': device_id, 'items': snapshot}
            if legacy_progress_only:
                self.broadcaster.publish(event, legacy_progress_only=True)
            else:
                self.broadcaster.publish(event)

    def _handle_item_finished(self, device_id: str, item: QueueItem) -> None:
        with self._lock:
            previous_items = list(self._queues.get(device_id, ()))
            previous_run = deepcopy(self._plan_runs.get(item.group_id))
            if self._replace_item_locked(device_id, item) is None:
                return
            key = None
            try:
                key = self._record_completion_locked(device_id, item)
                plan_note = self._advance_plan_locked(device_id, item)
                snapshot = self._save_queues_locked()[device_id]
            except Exception:
                self._queues[device_id] = previous_items
                if previous_run is not None:
                    self._plan_runs[item.group_id] = previous_run
                if key is not None:
                    self._completions.pop(key, None)
                raise
            device = self._devices.get(device_id)
            device_name = device.name if device else device_id
            if device and item.status in ('done', 'failed'):
                run_id = item.run_id if item.status == 'failed' and item.error else ''
                recent_error = (item.error, run_id, item.task_name if run_id else '')
                if recent_error != (device.last_error, device.last_error_run_id, device.last_error_task):
                    device.last_error, device.last_error_run_id, device.last_error_task = recent_error
                    try:
                        self._save_devices_locked()
                    except OSError:
                        logger.warning('无法保存设备最近任务状态', exc_info=True)
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        if plan_note:
            self.log_store.append(device_id, level=plan_note[0], logger_name='yys.console', kind='step',
                                  event='plan.round', task=plan_note[1], message=plan_note[2])
        self.broadcaster.publish({
            'type': 'task_finished',
            'device_id': device_id,
            'device_name': device_name,
            'item': item.to_dict(),
        })
        self._drain_completions()

    @staticmethod
    def _completion_notice(entry: dict[str, Any]) -> TaskNotice | None:
        missing_cards = ()
        if entry['task'] == 'barrier_card' and entry['status'] == 'skipped' and not entry['error']:
            missing_cards = missing_barrier_card_types((entry['result'] or {}).get('details'))
        if entry['status'] not in ('done', 'failed') and not missing_cards:
            return None
        return TaskNotice(task_name=entry['task_name'], status=entry['status'], finished_at=entry['finished_at'],
                          completed=entry['completed'], target=entry['progress_target'],
                          device_name=entry['device_name'], run_id=entry['run_id'], missing_card_types=missing_cards)

    def _report_push_error(self, entry: dict[str, Any], reason: str) -> None:
        self.log_store.append(entry['device_id'], level='WARNING', logger_name='yys.notifications',
                              task=entry['task_name'], event='push.failed', message=f'消息推送失败 · {reason}')

    def _record_completion_locked(self, device_id: str, item: QueueItem, *, notify: bool = True) -> str:
        device = self._devices.get(device_id)
        key = f'{item.id}-{item.attempt_id or "interrupted"}'
        entry = {**item.to_dict(), 'id': key, 'queue_item_id': item.id, 'device_id': device_id,
                 'device_name': device.name if device else device_id, 'finished_at': item.finished_at or now_iso()}
        destination = ''
        if notify and (notice := self._completion_notice(entry)):
            try:
                destination = self.notifications.destination_for(notice)
            except PushError as error:
                self._report_push_error(entry, str(error))
        self._completions[key] = {
            'entry': entry, 'history_pending': True, 'destination': destination, 'sending': False,
        }
        return key

    def _drain_completions(self) -> None:
        with self._lock:
            if self._closed:
                return
            for key, completion in list(self._completions.items()):
                self._save_completion_history_locked(key, completion)
                if (completion['destination'] and not completion['sending'] and key not in self._queued_notices):
                    self._queue_push_locked(key, completion)
            self._save_completion_progress_locked()

    def _save_completion_history_locked(self, key: str, completion: dict[str, Any]) -> None:
        if completion['history_pending']:
            entry = completion['entry']
            try:
                append_queue_history(self.workspace_dir, entry)
            except (OSError, ValueError):
                if key not in self._history_errors:
                    self._history_errors.add(key)
                    self.log_store.append(entry['device_id'], level='WARNING', logger_name=__name__,
                                          task=entry['task_name'], event='history.write_failed',
                                          message='任务已结束，历史写入失败，稍后补写')
            else:
                self._history_errors.discard(key)
                # The saved completion can replay this history entry by ID until the next queue write.
                completion['history_pending'] = False
        if not completion['history_pending'] and not completion['destination']:
            del self._completions[key]

    def _queue_push_locked(self, key: str, completion: dict[str, Any]) -> None:
        entry = completion['entry']
        notice = self._completion_notice(entry)
        if notice is None:
            self._settle_push(key, 'skipped')
            return
        self._queued_notices.add(key)
        accepted = self.notifications.publish(
            notice, partial(self._report_push_error, entry), destination=completion['destination'],
            before_send=partial(self._begin_push, key), on_settled=partial(self._settle_push, key),
        )
        if not accepted:
            self._queued_notices.discard(key)

    def _begin_push(self, key: str) -> bool:
        with self._lock:
            completion = self._completions.get(key)
            if self._closed or completion is None or completion['sending']:
                return False
            completion['sending'] = True
            try:
                self._save_queues_locked()
            except OSError:
                completion['sending'] = False
                self._report_completion_save_failure()
                return False
            return True

    def _settle_push(self, key: str, status: str) -> None:
        with self._lock:
            self._queued_notices.discard(key)
            completion = self._completions.get(key)
            if self._closed or completion is None or status == 'pending':
                return
            completion.update(destination='', sending=False)
            if status == 'unknown':
                self._mark_push_unknown(completion)
            self._completion_dirty = True
            self._save_completion_history_locked(key, completion)
            self._save_completion_progress_locked()

    @staticmethod
    def _mark_push_unknown(completion: dict[str, Any]) -> None:
        completion.update(destination='', sending=False, history_pending=True)
        completion['entry']['push_status'] = 'unknown'

    def _save_completion_progress_locked(self) -> None:
        if self._completion_dirty:
            try:
                self._save_queues_locked()
            except OSError:
                self._report_completion_save_failure()

    def _report_completion_save_failure(self) -> None:
        if not self._completion_save_failed:
            self._completion_save_failed = True
            logger.warning('任务完成记录暂时无法保存，稍后重试', exc_info=True)

    def _replace_item_locked(self, device_id: str, item: QueueItem) -> tuple[int, QueueItem] | None:
        queue = self._queues.get(device_id, [])
        for index, old in enumerate(queue):
            if old.id == item.id:
                if old.attempt_id != item.attempt_id:
                    return None
                if old.status in TERMINAL_QUEUE_STATUSES:
                    return None
                queue[index] = QueueItem.from_dict(item.to_dict())
                queue[index].rounds = old.rounds  # "finish this round" can change while a worker is active
                return index, old
        return None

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
                # Adding this "task" applies the plan of that id: its tasks are queued one by one.
                'plan_id': plans.PLAN_FOR_TASK.get(spec.key, ''),
                **({'card_types': list(BARRIER_CARD_TYPES)} if spec.key == 'barrier_card' else {}),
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
        front: bool = False,
    ) -> list[dict[str, Any]]:
        """Validate everything, then add all items with one save: all of the batch or none.

        With an occurrence_id (a schedule firing), a batch already in the queue is not added
        again; the call returns an empty list. `front` puts the batch ahead of everything still
        waiting (right after what is running). 一键日常 / 一键绘卷 are plans: adding one queues
        its tasks one by one as a group.
        """
        self._ensure_device(device_id)
        items: list[QueueItem] = []
        runs: dict[str, dict[str, Any]] = {}
        for entry in entries:
            task, times, options = entry['task'], entry.get('times'), entry.get('options')
            spec = find_task(task)
            if spec is None:
                raise ValueError(f'未知任务: {task}')
            validate_task_times(spec.key, times)
            options = validate_task_options(spec.key, options)
            with self._lock:
                plan = self._presets.get(plans.PLAN_FOR_TASK.get(spec.key, ''))
            if plan is not None and plan.items:
                rounds = times if spec.key == 'scroll' and times else plan.rounds
                items += self._open_run(runs, plan, device_id, rounds=rounds, schedule_id=schedule_id,
                                        occurrence_id=occurrence_id)
            else:
                items.append(self._make_item(spec, times, options, schedule_id, occurrence_id))
        return self._commit_items(device_id, items, runs, occurrence_id=occurrence_id, front=front)

    def _make_item(self, spec, times, options, schedule_id: str, occurrence_id: str, *,
                   group: tuple[str, dict[str, Any]] | None = None, plan_index: int = -1) -> QueueItem:
        return QueueItem(
            id=new_id('q'), task=spec.key, task_name=spec.name,
            times=int(times) if times is not None else None, options=dict(options or {}),
            status='pending', created_at=now_iso(), schedule_id=schedule_id, occurrence_id=occurrence_id,
            group_id=group[0] if group else '', group_name=group[1]['name'] if group else '',
            round=group[1]['round'] if group else 0, rounds=group[1]['rounds'] if group else 0,
            plan_index=plan_index,
        )

    def _flatten_plan_items(self, preset: QueuePreset) -> list[dict[str, Any]]:
        """A preset may still name 一键日常/一键绘卷 as an entry: put that plan's tasks in its place."""
        flat: list[dict[str, Any]] = []
        for entry in preset.items:
            find_task(str(entry.get('task') or ''))
            with self._lock:
                inner = self._presets.get(plans.PLAN_FOR_TASK.get(entry.get('task'), ''))
            if inner is not None and inner.id != preset.id and inner.items:
                # 一键绘卷 ×N in a saved plan means N rounds of its tasks (as the composite task did).
                repeat = entry.get('times') if entry.get('task') == 'scroll' and entry.get('times') else inner.rounds
                for _ in range(max(1, int(repeat or 1))):
                    flat += [dict(item) for item in inner.items]
            else:
                flat.append(dict(entry))
        return flat

    def _open_run(self, runs: dict[str, dict[str, Any]], preset: QueuePreset, device_id: str, *,
                  rounds: int, schedule_id: str, occurrence_id: str) -> list[QueueItem]:
        """Start a plan run and return the queue items of its first round."""
        items = self._flatten_plan_items(preset)
        for entry in items:
            validate_task_times(find_task(entry['task']).key, entry.get('times'))
        run = plans.new_run(name=preset.name, items=items, rounds=rounds,
                            rest=preset.rest, device_id=device_id, schedule_id=schedule_id, rng=self._rng)
        group_id = new_id('plan')
        runs[group_id] = run
        return [self._make_item(find_task(e['task']), e.get('times'), e.get('options'), schedule_id,
                                occurrence_id, group=(group_id, run), plan_index=e['plan_index'])
                for e in plans.round_entries(run, now=self._clock(), rng=self._rng)]

    def _commit_items(self, device_id: str, items: list[QueueItem], runs: dict[str, dict[str, Any]], *,
                      occurrence_id: str, front: bool) -> list[dict[str, Any]]:
        with self._lock:
            if occurrence_id and any(item.occurrence_id == occurrence_id
                                     for queue in self._queues.values() for item in queue):
                return []
            queue = self._queues.setdefault(device_id, [])
            position = len(queue)
            if front:
                position = next((i for i, old in enumerate(queue) if old.status == 'pending'), len(queue))
            queue[position:position] = items
            self._plan_runs.update(runs)
            try:
                snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                del queue[position:position + len(items)]
                for group_id in runs:
                    self._plan_runs.pop(group_id, None)
                raise
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return [item.to_dict() for item in items]

    def _advance_plan_locked(self, device_id: str, item: QueueItem) -> tuple[str, str, str] | None:
        """A plan task ended: when it was the round's last one, queue the next round in its place."""
        run = self._plan_runs.get(item.group_id) if item.group_id else None
        if run is None:
            return None
        plans.note_finished(run, item, now=self._clock())
        queue = self._queues.get(device_id, [])
        if any(q.group_id == item.group_id and q.status not in TERMINAL_QUEUE_STATUSES for q in queue):
            return None
        name, done_round, rounds = run['name'], run['round'], run['rounds']
        if run.get('broken'):
            del self._plan_runs[item.group_id]
            if rounds != 1:
                return ('WARNING', name, f'「{name}」停在第 {done_round}/{rounds or "∞"} 轮：{run["broken"]}，不再继续循环')
            return None
        if rounds and done_round >= rounds:
            del self._plan_runs[item.group_id]
            return ('INFO', name, f'「{name}」{rounds} 轮全部完成') if rounds > 1 else None
        run['round'] = done_round + 1
        entries = plans.round_entries(run, now=self._clock(), rng=self._rng)
        new_items = [self._make_item(find_task(e['task']), e.get('times'), e.get('options'),
                                     run.get('schedule_id', ''), '', group=(item.group_id, run), plan_index=e['plan_index'])
                     for e in entries]
        if not new_items:
            del self._plan_runs[item.group_id]
            return None
        last = max((i for i, q in enumerate(queue) if q.group_id == item.group_id), default=None)
        if last is None:
            last = next((i for i, q in enumerate(queue) if q.status == 'pending'), len(queue)) - 1
        queue[last + 1:last + 1] = new_items
        if run.get('compact'):
            # Results are already archived in run history. Continuous loops keep only one
            # round in the live queue instead of growing memory and queues.json forever.
            queue[:] = [q for q in queue if q.group_id != item.group_id or q.status not in TERMINAL_QUEUE_STATUSES]
        rest = new_items[0].options.get('rest_s')
        tail = f'，先随机休息 {rest} 秒' if rest else ''
        return ('INFO', name, f'「{name}」第 {run["round"]}/{rounds or "∞"} 轮开始{tail}')

    @staticmethod
    def _reset_queue_item(target: QueueItem) -> None:
        target.status = 'pending'
        target.attempt_id = ''
        target.run_id = ''
        target.completed = 0
        target.progress_target = None
        target.result = None
        target.error = ''
        target.report_path = ''
        target.started_at = ''
        target.finished_at = ''
        # A manual replay is independent from its original plan/schedule occurrence.
        target.group_id = target.group_name = target.schedule_id = target.occurrence_id = ''
        target.round = target.rounds = 0
        target.plan_index = -1
        target.options.pop('rest_s', None)

    def update_queue_item(self, device_id: str, item_id: str, patch: dict[str, Any]) -> list[dict[str, Any]]:
        """Edit an unclaimed item and its future loop slot, without changing global settings."""
        self._ensure_device(device_id)
        if not patch or set(patch) - {'task', 'times', 'options'}:
            raise ValueError('仅支持修改任务类型、执行次数和任务选项')
        with self._lock:
            queue = self._queues.get(device_id, [])
            target = next((q for q in queue if q.id == item_id), None)
            if target is None:
                raise KeyError(f'Unknown queue item: {item_id}')
            if target.status in ('running', 'paused'):
                raise ValueError('运行中或已暂停的任务请先停止再修改')
            spec = find_task(patch.get('task', target.task))
            if spec is None or spec.key in plans.PLAN_FOR_TASK:
                raise ValueError('请选择单个任务；组合方案请通过添加任务加入')
            times = patch.get('times', target.times)
            validate_task_times(spec.key, times)
            options = validate_task_options(spec.key, patch.get('options'))
            old_queue, old_runs = deepcopy(queue), deepcopy(self._plan_runs)
            if target.status in TERMINAL_QUEUE_STATUSES:
                self._reset_queue_item(target)
                queue.remove(target)
                queue.append(target)
            if spec.key != target.task:
                target.options = {}  # do not carry another task's scroll profile/rest into it
            if 'options' in patch and spec.key == 'barrier_card':
                target.options.pop('card_types', None)
                target.options.update(options)
            target.task, target.task_name, target.times = spec.key, spec.name, times
            run = self._plan_runs.get(target.group_id)
            if run and 0 <= target.plan_index < len(run['items']):
                run['items'][target.plan_index] = {
                    'task': spec.key, 'times': times,
                    'options': {k: v for k, v in target.options.items() if k != 'rest_s'},
                }
            try:
                snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                self._queues[device_id], self._plan_runs = old_queue, old_runs
                raise
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def repeat_queue(self, device_id: str, item_ids: list[str], *, rounds: int = 1) -> list[dict[str, Any]]:
        """Run the selected queue snapshot in order; zero rounds means until stopped."""
        self._ensure_device(device_id)
        if type(rounds) is not int or rounds < 0:
            raise ValueError('循环轮数必须为正整数，持续循环使用 0')
        if not isinstance(item_ids, list) or not item_ids or any(not isinstance(i, str) for i in item_ids):
            raise ValueError('请选择要运行的队列任务')
        if len(set(item_ids)) != len(item_ids):
            raise ValueError('任务不能重复选择')
        with self._lock:
            queue = self._queues.get(device_id, [])
            if any(q.status in ('running', 'paused') for q in queue):
                raise ValueError('请先停止当前任务，再重新运行队列')
            by_id = {q.id: q for q in queue}
            if any(i not in by_id for i in item_ids):
                raise ValueError('队列已变化，请刷新后重新选择')
            selected = [by_id[i] for i in item_ids]
            old_queue, old_runs = deepcopy(queue), deepcopy(self._plan_runs)
            entries = [{'task': q.task, 'times': q.times,
                        'options': {k: v for k, v in q.options.items() if k != 'rest_s'}} for q in selected]
            preset = QueuePreset(id='', name='任务队列循环' if rounds != 1 else '重新运行队列', items=entries)
            runs: dict[str, dict[str, Any]] = {}
            items = self._open_run(runs, preset, device_id, rounds=max(1, rounds), schedule_id='', occurrence_id='')
            for run in runs.values():
                run['rounds'], run['compact'] = rounds, True
            for q in items:
                q.rounds = rounds
            replaced_groups = {q.group_id for q in selected if q.group_id and q.status == 'pending'}
            for group in replaced_groups:
                self._plan_runs.pop(group, None)
            for q in queue:
                if q.group_id in replaced_groups:
                    q.rounds = q.round
            queue[:] = [q for q in queue if not (q.id in item_ids and q.status == 'pending')]
            # Start this selection before other waiting items, retaining ended rows as history.
            position = next((i for i, q in enumerate(queue) if q.status == 'pending'), len(queue))
            queue[position:position] = items
            self._plan_runs.update(runs)
            try:
                snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                self._queues[device_id], self._plan_runs = old_queue, old_runs
                raise
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def end_queue_loops(self, device_id: str) -> list[dict[str, Any]]:
        """Finish this round, without generating any further rounds."""
        self._ensure_device(device_id)
        with self._lock:
            queue = self._queues.get(device_id, [])
            old_queue, old_runs = deepcopy(queue), deepcopy(self._plan_runs)
            groups = {q.group_id for q in queue if q.status not in TERMINAL_QUEUE_STATUSES}
            for group in groups:
                self._plan_runs.pop(group, None)
            for q in queue:
                if q.group_id in groups and q.group_id:
                    q.rounds = q.round
            try:
                snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                self._queues[device_id], self._plan_runs = old_queue, old_runs
                raise
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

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
            if target.group_id and target.status not in TERMINAL_QUEUE_STATUSES:
                self._plan_runs.pop(target.group_id, None)   # removing a waiting task ends the plan's loop
            snapshot = self._save_queues_locked()[device_id]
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
            snapshot = self._save_queues_locked()[device_id]
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def prioritize_queue_item(self, device_id: str, item_id: str) -> list[dict[str, Any]]:
        return self.move_queue_item(device_id, item_id, 1)

    def move_queue_item(self, device_id: str, item_id: str, position: int) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            queue = self._queues.get(device_id, [])
            target = next((item for item in queue if item.id == item_id), None)
            if target is None:
                raise KeyError(f'Unknown queue item: {item_id}')
            if target.status != 'pending':
                raise ValueError('只有待执行任务可以调整位置')
            pending = [item for item in queue if item.status == 'pending']
            if type(position) is not int or not 1 <= position <= len(pending):
                raise ValueError(f'请输入 1 到 {len(pending)} 之间的待执行位置')
            if pending[position - 1] is target:
                return [item.to_dict() for item in queue]
            pending.remove(target)
            pending.insert(position - 1, target)
            waiting = iter(pending)
            self._queues[device_id] = [next(waiting) if item.status == 'pending' else item for item in queue]
            try:
                snapshot = self._save_queues_locked()[device_id]
            except Exception:
                self._queues[device_id] = queue
                raise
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
            kept_ids = {item.id for item in kept}
            for item in queue:
                if item.group_id and (not only_finished or (item.id not in kept_ids and item.status not in TERMINAL_QUEUE_STATUSES)):
                    self._plan_runs.pop(item.group_id, None)
            self._queues[device_id] = kept
            snapshot = self._save_queues_locked()[device_id]
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def retry_queue_item(self, device_id: str, item_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            queue = self._queues.get(device_id, [])
            target = next((item for item in queue if item.id == item_id), None)
            if target is None:
                raise KeyError(f'Unknown queue item: {item_id}')
            if target.status not in TERMINAL_QUEUE_STATUSES:
                raise ValueError('只有已结束的任务可以重新运行')
            old_queue = deepcopy(queue)
            self._reset_queue_item(target)
            queue.remove(target)
            queue.append(target)
            try:
                snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                self._queues[device_id] = old_queue
                raise
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return snapshot

    def list_presets(self) -> list[dict[str, Any]]:
        with self._lock:
            return [preset.to_dict() for preset in self._presets.values()]

    def save_preset(self, name: str, items: list[dict[str, Any]], *, preset_id: str = '',
                    rounds: int = 1, rest: bool = False, description: str = '') -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError('预设名称不能为空')
        if type(rounds) is not int or rounds < 1:
            raise ValueError('循环轮数必须是正整数')
        if type(rest) is not bool:
            raise ValueError('rest must be boolean')
        normalized_items: list[dict[str, Any]] = []
        for entry in items:
            spec = find_task(str(entry.get('task') or ''))
            if spec is None:
                raise ValueError(f'预设包含未知任务: {entry.get("task")}')
            raw_times = entry.get('times')
            validate_task_times(spec.key, raw_times)
            options = entry.get('options')
            if isinstance(options, dict):
                options = {key: value for key, value in options.items() if key != 'rest_s'}
            if options != {'profile': 'scroll'}:
                options = validate_task_options(spec.key, options)
            normalized_items.append({
                'task': spec.key,
                'times': int(raw_times) if raw_times is not None else None,
                'options': options,
            })
        pid = preset_id.strip() or new_id('preset')
        preset = QueuePreset(id=pid, name=clean_name, items=normalized_items, created_at=now_iso(),
                             rounds=rounds, rest=rest, description=str(description or '')[:300])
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

    def apply_preset(self, device_id: str, preset_id: str, *, occurrence_id: str = '',
                     front: bool = False, schedule_id: str = '') -> list[dict[str, Any]]:
        """Queue the first round of a plan; later rounds follow as each round ends."""
        self._ensure_device(device_id)
        with self._lock:
            preset = self._presets.get(preset_id)
            if preset is None:
                raise KeyError(f'Unknown preset: {preset_id}')
        runs: dict[str, dict[str, Any]] = {}
        items = self._open_run(runs, preset, device_id, rounds=preset.rounds, schedule_id=schedule_id,
                               occurrence_id=occurrence_id)
        return self._commit_items(device_id, items, runs, occurrence_id=occurrence_id, front=front)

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
        self.end_queue_loops(device_id)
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
                    snapshot = self._save_queues_locked()[device_id]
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
        with self._lock:
            device_ids = list(self._devices)
        for device_id in device_ids:
            self.end_queue_loops(device_id)
        self.pool.stop_all(wait=wait)

    def skip_all(self) -> list[dict[str, Any]]:
        with self._lock:
            ids = list(self._devices)
        return [self.skip_device(device_id) for device_id in ids]

    def capture_screenshot(self, device_id: str, *, use_task_frame: bool = False,
                           defer_encode: bool = False) -> dict[str, Any]:
        self._ensure_device(device_id)
        return self.pool.get(device_id).capture_screenshot(use_task_frame=use_task_frame, defer_encode=defer_encode)

    def get_screenshot_png(self, device_id: str) -> tuple[bytes | None, str]:
        self._ensure_device(device_id)
        return self.pool.get(device_id).cached_screenshot()

    def get_screenshot_preview(self, device_id: str) -> tuple[bytes | None, str]:
        self._ensure_device(device_id)
        return self.pool.get(device_id).cached_screenshot(preview=True)

    # --- Schedules & Foster ---

    def _occurrence_delivered(self, occurrence_id: str) -> bool:
        with self._lock:
            return any(item.occurrence_id == occurrence_id
                       for queue in self._queues.values() for item in queue)

    def _cut_in(self, device_id: str, entry: dict[str, Any], *, schedule_id: str, occurrence_id: str) -> None:
        """Put one task ahead of everything waiting and, if a task is running, run it inside that run."""
        added = self.enqueue_batch(device_id, [entry], schedule_id=schedule_id,
                                   occurrence_id=occurrence_id, front=True)
        if not added:
            return
        try:
            worker = self.pool.get(device_id)
        except KeyError:
            return
        worker.interrupt(added[0]['task'], lambda run_id: self._claim_pending(device_id, added[0]['id'], run_id=run_id),
                         times=added[0]['times'])

    def _handle_schedule_trigger(self, rule: ScheduleRule, occurrence_id: str = '') -> None:
        if rule.cut_in and rule.target_type == 'preset':
            # A preset is several tasks: it goes to the front of the queue as a block.
            self.apply_preset(rule.device_id, rule.target_key, occurrence_id=occurrence_id, front=True)
        elif rule.cut_in:
            self._cut_in(rule.device_id, {'task': rule.target_key, 'times': rule.times, 'options': rule.options},
                         schedule_id=rule.id, occurrence_id=occurrence_id)
        elif rule.target_type == 'preset':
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

    def _claim_pending(self, device_id: str, item_id: str, *, run_id: str) -> QueueItem | None:
        """Take one specific waiting item out of the queue order (it is about to run as a cut-in)."""
        with self._lock:
            for index, item in enumerate(self._queues.get(device_id, [])):
                if item.id == item_id and item.status == 'pending':
                    return self._claim_item_locked(device_id, index, run_id=run_id)
        return None

    def _handle_foster_trigger(self, foster_cfg: FosterScheduleConfig, due_iso: str, occurrence_id: str = '') -> None:
        # 寄养 is time-critical: it goes ahead of everything waiting, and if a task is running it
        # cuts in at that task's next round boundary instead of waiting for the task to finish.
        self._cut_in(foster_cfg.device_id, {'task': 'foster', 'times': 1}, schedule_id='foster',
                     occurrence_id=occurrence_id)
        if foster_cfg.auto_start:
            self.start_device(foster_cfg.device_id)

    def list_schedules(self) -> dict[str, Any]:
        return self.scheduler.list_state()

    def upsert_schedule(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._ensure_device(str(payload.get('device_id') or ''))
        for name in ('enabled', 'auto_start', 'cut_in'):
            if name in payload and type(payload[name]) is not bool:
                raise ValueError(f'{name} must be boolean')
        validate_task_times('', payload.get('times'))
        rule_id = str(payload.get('id') or '').strip() or new_id('sched')
        rule = ScheduleRule.from_dict({**payload, 'id': rule_id, 'options': {}})
        if rule.target_type == 'preset':
            with self._lock:
                if rule.target_key not in self._presets:
                    raise ValueError(f'未知预设: {rule.target_key}')
            validate_task_options('', payload.get('options'))
        else:
            spec = find_task(rule.target_key)
            validate_task_times(spec.key, rule.times)
            rule.options = validate_task_options(spec.key, payload.get('options'))
        saved = self.scheduler.upsert_rule(rule)
        return saved.to_dict()

    def set_schedule_enabled(self, rule_id: str, enabled: bool) -> dict[str, Any]:
        return self.scheduler.set_rule_enabled(rule_id, enabled)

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

    def _owns_run(self, device_id: str, run_id: str) -> bool:
        if not run_id:
            return False
        with self._lock:
            if any(item.run_id == run_id for item in self._queues.get(device_id, ())):
                return True
        return any(row.get('device_id') == device_id and row.get('run_id') == run_id
                   for row in load_queue_history(self.workspace_dir))

    def get_failure_image(self, device_id: str, run_id: str, report_id: str) -> Path | None:
        self._ensure_device(device_id)
        if self._owns_run(device_id, run_id):
            return resolve_failure_image(self.workspace_dir, run_id, report_id)
        return None

    def query_logs(self, device_id: str, *, archive: bool = False, **filters: Any) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        if not archive:
            return self.log_store.query(device_id, **filters)
        run_id = str(filters.get('run_id') or '').strip()
        if self._owns_run(device_id, run_id):
            return filter_log_entries(load_archived_run_logs(self.workspace_dir, device_id, run_id), **filters)
        return []

    def export_logs(self, device_id: str, **filters: Any) -> str:
        return format_log_text(self.query_logs(device_id, limit=0, **filters))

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
