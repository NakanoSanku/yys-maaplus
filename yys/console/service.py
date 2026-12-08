"""Pure domain service coordinating devices, queues, presets, workers, schedules, and logs."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy

from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from dataclasses import replace
from functools import partial
import logging
import random
import threading
from typing import Any, Callable
from uuid import NAMESPACE_URL, uuid4, uuid5

from ..bootstrap import resolve_device_identity
from ..diagnostics import ManualResumeCheck
from ..notifications import PushError, PushNotifications, TaskNotice
from ..paths import within_project
from ..persistence import Journal, ROSTER_CATALOG_JOURNAL, device_state_root
from ..tasks import (
    DEFAULT_CUT_IN_KEYS, INTERNAL_TASK_KEYS, REMAINING_QUEUE_KEYS,
    find_task, strip_retired_options, task_option_keys, validate_task_options,
    validate_task_times,
)
from .config_store import (
    TaskFormDefaults,
    create_config_from_example,
    read_config_view,
    render_form_patch,
    save_raw_toml,
    task_form_defaults,
    validate_toml_text,
)
from .ui_config import load_ui_config, save_ui_config as persist_ui_config
from .cleanup import CleanupManager
from .completions import (
    can_retry_schedule_failure, completion_is_settled, completion_notice, countdown_due, load_completion,
    retry_delay_minutes,
)
from .device_input import DeviceInput, IdleInputFn
from .paths import config_path as resolve_config_path, validate_adb_path, validate_device_id
from .worker import serialized_lifecycle, serialized_config
from .task_info import task_catalog
from .discovery import discover_devices
from .history import (
    append_queue_history, list_failure_images, load_archived_run_logs, load_queue_history, resolve_failure_image,
    scan_run_history,
)
from .history_stats import aggregate_history_stats
from .logs import (
    DeviceLogStore,
    EventBroadcaster,
    ensure_log_capture_installed,
    filter_log_entries,
    format_log_text,
)
from .models import (
    DeviceConfig,
    MAX_SCHEDULE_RETRIES,
    QUEUE_STATUSES,
    QueueItem,
    QueuePreset,
    ScheduleRule,
    TERMINAL_QUEUE_STATUSES,
    new_id,
    now_iso,
    read_json,
    validate_schedule_retry_settings,
    write_json,
)
from . import backup, plans
from .pool import WorkerPool
from .scheduler import ScheduleManager, parse_iso_dt


# Built-in presets of removed tasks: dropped from saved data on load.
RETIRED_PRESET_IDS = frozenset({'preset-daily-oneclick', 'plan-daily', 'plan-scroll'})
DEFAULT_PRESETS: list[dict[str, Any]] = []
logger = logging.getLogger(__name__)
MANUAL_PENDING_HINT = '。该任务仍在原排队位置。'
def _known_task(key: Any) -> bool:
    try:
        find_task(str(key or ''))
    except ValueError:
        return False
    return True


def _with_reason(hold: dict[str, Any], reason: str) -> dict[str, Any]:
    updated = dict(hold)
    if hold.get('waiting_to_start') or str(hold.get('reason') or '').endswith(MANUAL_PENDING_HINT):
        reason += MANUAL_PENDING_HINT
    updated['reason'] = reason
    return updated


class QueueEditConflict(ValueError):
    """The requested change refers to a queue state that has changed."""


class _QueueEdit:
    """Result of one `ConsoleService._queue_edit`: the saved queue, as dictionaries."""
    __slots__ = ('snapshot',)

    def __init__(self) -> None:
        self.snapshot: list[dict[str, Any]] = []


class ConsoleService:
    """Thread-safe application layer behind HTTP/WS transport."""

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
        self._history_errors: set[str] = set()
        self._completion_dirty = False
        self._completion_save_failed = False
        self._renewal_save_failed = False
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
            idle_input_fn=idle_input_fn,
            identity_resolver=self._resolve_worker_identity,
        )
        self.pool.sync_devices(list(self._devices.values()))

        self.scheduler = ScheduleManager(
            self.workspace_dir,
            broadcaster=self.broadcaster,
            on_trigger=self._handle_schedule_trigger,
            clock=clock,
            is_delivered=self._occurrence_delivered,
            on_poll=self._poll_schedules,
        )
        self._drop_rules_of_removed_tasks()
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

    def _device_state_root(self, device_id: str) -> Path | None:
        with self._lock:
            device = self._devices.get(device_id)
            identity = (device.identity or device.serial) if device else ''
            return device_state_root(self.workspace_dir, identity) if identity else None

    def get_roster_presets(self, device_id: str) -> dict[str, Any]:
        root = self._device_state_root(device_id)
        if root is None:
            raise KeyError(f'Unknown device: {device_id}')
        catalog = Journal(ROSTER_CATALOG_JOURNAL, root=root)
        within_project(catalog.path, root)
        stored = catalog.read()
        return {'updated_at': stored.get('updated_at', ''), 'groups': stored.get('groups', [])}

    @serialized_config
    def get_task_defaults(self, device_id: str) -> TaskFormDefaults:
        device = self._ensure_device(device_id)
        path = resolve_config_path(device.config_file, self.workspace_dir)
        try:
            defaults = task_form_defaults(path.read_text(encoding='utf-8-sig'), path)
        except FileNotFoundError as exc:
            raise ValueError('设备配置文件不存在，请检查设备配置') from exc
        except (OSError, ValueError) as exc:
            raise ValueError('设备配置不可用，请检查配置文件') from exc
        return {task: values.copy() for task, values in defaults.items()}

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
        raw = read_json(self._devices_path, {'devices': []}, quarantine=True)
        raw_devices = raw.get('devices')
        with self._lock:
            self._devices = {}
            for item in (raw_devices if isinstance(raw_devices, list) else []):
                try:
                    dev = DeviceConfig.from_dict(item)
                except (KeyError, TypeError, AttributeError):
                    logger.error('忽略无法读取的设备记录: %r', item)
                    continue
                self._devices[dev.id] = dev

    def _save_devices_locked(self) -> None:
        write_json(self._devices_path, {'devices': [d.to_dict() for d in self._devices.values()]})

    def _load_and_recover_queues(self) -> None:
        raw = read_json(self._queues_path, {'queues': {}, 'presets': DEFAULT_PRESETS}, quarantine=True)
        recovered = False
        interrupted: list[tuple[str, QueueItem]] = []
        with self._lock:
            self._progress_generation = str(raw.get('progress_generation') or '')
            progress = self._read_queue_progress(self._progress_generation)
            retry_counts = raw.get('schedule_retry_counts')
            if isinstance(retry_counts, dict):
                self._schedule_retry_counts = {
                    key: value for key, value in retry_counts.items()
                    if key and type(value) is int and 1 <= value <= MAX_SCHEDULE_RETRIES
                }
            self._completions = {}
            raw_completions = raw.get('completions')
            for key, saved_completion in (raw_completions.items() if isinstance(raw_completions, dict) else ()):
                completion = load_completion(saved_completion)
                if completion is None:
                    logger.error('忽略无法读取的任务完成记录 %s', key)
                    recovered = True
                else:
                    self._completions[str(key)] = completion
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
            raw_queues = raw.get('queues')
            for dev_id, raw_items in (raw_queues.items() if isinstance(raw_queues, dict) else ()):
                device_progress = progress.get(dev_id)
                if not isinstance(device_progress, dict):
                    device_progress = {}
                parsed: list[QueueItem] = []
                for entry in (raw_items if isinstance(raw_items, list) else []):
                    try:
                        spec = find_task(str(entry.get('task') or ''))
                        QueueItem.from_dict(entry)
                    except ValueError:
                        recovered = True  # a task that was removed from the catalog
                        continue
                    except (KeyError, TypeError, AttributeError):
                        logger.error('忽略无法读取的队列记录: %r', entry)
                        recovered = True
                        continue
                    if isinstance(entry.get('options'), dict):
                        options = strip_retired_options(spec.key, entry['options'])
                        if options != entry['options']:
                            entry = {**entry, 'options': options}
                            recovered = True  # a retired task option
                    saved = device_progress.get(entry.get('id'))
                    if (isinstance(saved, dict) and entry.get('status') in ('running', 'paused')
                            and entry.get('attempt_id') and saved.get('attempt_id') == entry['attempt_id']
                            and type(saved.get('completed')) is int
                            and 'progress_target' in saved
                            and (saved['progress_target'] is None or type(saved['progress_target']) is int)):
                        entry = {**entry, 'completed': saved['completed'], 'progress_target': saved['progress_target']}
                        if 'confirmed_challenge' in saved:
                            entry['confirmed_challenge'] = saved['confirmed_challenge']
                        if 'run_parameters' in saved:
                            entry['run_parameters'] = saved['run_parameters']
                    item = QueueItem.from_dict(entry)
                    if item.status == 'pending' and (item.task, item.task_name) != (spec.key, spec.name):
                        item.task, item.task_name = spec.key, spec.name
                        recovered = True
                    if item.status in ('running', 'paused'):
                        item.status = 'failed'
                        item.error = 'interrupted'
                        item.finished_at = item.finished_at or now_iso()
                        recovered = True
                        interrupted.append((dev_id, item))
                        self._record_completion_locked(dev_id, item, notify=False, interrupted=True)
                    elif (known_history is not None and item.attempt_id and item.status in TERMINAL_QUEUE_STATUSES
                          and f'{item.id}-{item.attempt_id}' not in known_history):
                        self._record_completion_locked(dev_id, item, notify=False)
                        recovered = True
                    parsed.append(item)
                self._queues[dev_id] = parsed

            if 'manual_holds' in raw:
                self._manual_holds = {
                    key: dict(hold) for key, hold in (raw['manual_holds'] or {}).items()
                    if key in self._devices and isinstance(hold, dict) and hold.get('run_id')
                }
            else:
                for dev_id, queue in self._queues.items():
                    latest = max(queue, key=lambda row: row.finished_at or row.started_at, default=None)
                    if latest and latest.manual_input_required and latest.run_id and dev_id in self._devices:
                        self._manual_holds[dev_id] = self._manual_hold_record(latest)
                        recovered = True

            self._presets = {}
            preset_rows = raw.get('presets')
            if preset_rows is None:
                preset_rows = DEFAULT_PRESETS
                recovered = True
            for p_raw in preset_rows:
                try:
                    preset = QueuePreset.from_dict(p_raw)
                except (KeyError, TypeError, ValueError, AttributeError):
                    logger.error('忽略无法读取的方案记录: %r', p_raw)
                    recovered = True
                    continue
                kept = [item for item in preset.items if _known_task(item.get('task'))]
                if preset.id in RETIRED_PRESET_IDS or not kept:
                    recovered = True
                    continue
                kept = [{**item, 'options': strip_retired_options(item['task'], item['options'])}
                        if isinstance(item.get('options'), dict) else item for item in kept]
                if kept != preset.items:
                    preset = replace(preset, items=kept)
                    recovered = True
                self._presets[preset.id] = preset
            self._plan_runs = {str(k): dict(v) for k, v in (raw.get('plan_runs') or {}).items()
                               if plans.is_valid_run(v)}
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

    def _queues_payload_locked(self, queues: dict[str, list[dict[str, Any]]],
                               presets: dict[str, QueuePreset]) -> dict[str, Any]:
        return {
            'queues': queues,
            'presets': [preset.to_dict() for preset in presets.values()],
            'plan_runs': self._plan_runs,
            'manual_holds': self._manual_holds,
            'completions': self._completions,
            'schedule_retry_counts': self._schedule_retry_counts,
            'progress_generation': self._progress_generation,
        }

    def _pop_next_pending(self, device_id: str) -> QueueItem | None:
        with self._lock:
            if device_id in self._manual_holds:
                return None
            for index, item in enumerate(self._queues.get(device_id, [])):
                if item.status == 'pending':
                    return self._claim_item_locked(device_id, index, run_id=uuid4().hex)
        return None

    def _claim_item_locked(self, device_id: str, index: int, *, run_id: str) -> QueueItem:
        items = self._queues[device_id]
        previous = items[index]
        items[index] = replace(previous, status='running', attempt_id=new_id('attempt'), started_at=now_iso(),
                               run_id=run_id, confirmed_challenge=None, run_parameters=None)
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
                          'progress_target': item.progress_target, 'confirmed_challenge': item.confirmed_challenge,
                          'run_parameters': item.run_parameters},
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
                and replace(current, completed=previous.completed, progress_target=previous.progress_target,
                            confirmed_challenge=previous.confirmed_challenge,
                            run_parameters=previous.run_parameters) == previous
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

    @staticmethod
    def _manual_hold_record(item: QueueItem) -> dict[str, Any]:
        result = item.result or {}
        hold = {'run_id': item.run_id, 'task_name': item.task_name}
        if item.status == 'pending':
            hold['waiting_to_start'] = True
        return _with_reason(hold, str(result.get('reason') or ''))

    def _publish_manual_hold_locked(self, device_id: str) -> None:
        self.broadcaster.publish({'type': 'manual_hold_updated', 'device_id': device_id,
                                  'manual_hold': self._manual_holds.get(device_id)})

    def _handle_item_finished(self, device_id: str, item: QueueItem) -> None:
        waiting_to_start = item.status == 'pending' and item.manual_input_required and bool(item.run_id)
        with self._lock:
            previous_items = list(self._queues.get(device_id, ()))
            previous_run = deepcopy(self._plan_runs.get(item.group_id))
            replacement = self._replace_item_locked(device_id, item)
            if replacement is None:
                return
            index, _ = replacement
            key = None
            plan_note = None
            retry_note = None
            loop_outcome: tuple[str, str] | None = None
            previous_hold = self._manual_holds.get(device_id)
            try:
                if item.manual_input_required and item.run_id:
                    self._manual_holds[device_id] = self._manual_hold_record(item)
                if waiting_to_start:
                    self._reset_queue_attempt(self._queues[device_id][index])
                else:
                    key = self._record_completion_locked(device_id, item)
                    completion = self._completions[key]
                    if failed_at := completion.pop('retry_failed_at', ''):
                        retry_note = self._prepare_schedule_retry_locked(completion, failed_at)
                    plan_note = self._advance_plan_locked(device_id, item)
                    loop_outcome = self._rotate_loop_locked(device_id, item)
                snapshot = self._save_queues_locked()[device_id]
            except Exception:
                self._queues[device_id] = previous_items
                if previous_run is not None:
                    self._plan_runs[item.group_id] = previous_run
                if key is not None:
                    self._completions.pop(key, None)
                if previous_hold is None:
                    self._manual_holds.pop(device_id, None)
                else:
                    self._manual_holds[device_id] = previous_hold
                raise
            device = self._devices.get(device_id)
            device_name = device.name if device else device_id
            if device and loop_outcome is not None and loop_outcome[0] == 'stop':
                device.queue_loop = False
                try:
                    self._save_devices_locked()
                except OSError:
                    logger.warning('无法保存队列循环开关', exc_info=True)
            verified_guild_stop = item.task == 'guild' and countdown_due(item.to_dict()) is not None
            if device and (item.status in ('done', 'failed')
                           or (verified_guild_stop and device.last_error_task == item.task_name)):
                run_id = item.run_id if item.status == 'failed' and item.error else ''
                recent_error = (item.error, run_id, item.task_name if run_id else '')
                if recent_error != (device.last_error, device.last_error_run_id, device.last_error_task):
                    device.last_error, device.last_error_run_id, device.last_error_task = recent_error
                    try:
                        self._save_devices_locked()
                    except OSError:
                        logger.warning('无法保存设备最近任务状态', exc_info=True)
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
            if previous_hold != self._manual_holds.get(device_id):
                self._publish_manual_hold_locked(device_id)
        if waiting_to_start:
            return
        if retry_note:
            message, abandoned = retry_note
            self._log_schedule_retry(completion['entry'], message, abandoned=abandoned)
            if not abandoned:
                self._publish_schedules()
        if plan_note:
            self.log_store.append(device_id, level=plan_note[0], logger_name='yys.console', kind='step',
                                  event='plan.round', task=plan_note[1], message=plan_note[2])
        if loop_outcome is not None and loop_outcome[0] == 'stop':
            self.log_store.append(device_id, level='WARNING', logger_name='yys.console', kind='step',
                                  event='queue.loop', task=item.task_name, message=loop_outcome[1])
            self.broadcaster.publish({'type': 'devices_updated'})
        self.broadcaster.publish({
            'type': 'task_finished',
            'device_id': device_id,
            'device_name': device_name,
            'item': item.to_dict(),
        })
        self._drain_completions()

    def _report_push_error(self, entry: dict[str, Any], reason: str) -> None:
        self.log_store.append(entry['device_id'], level='WARNING', logger_name='yys.notifications',
                              task=entry['task_name'], event='push.failed', message=f'消息推送失败 · {reason}')

    def _report_quiet_push_drop(self, notice: TaskNotice, message: str) -> None:
        self.log_store.append(notice.device_id, level='INFO', logger_name='yys.notifications',
                              task=notice.task_name, event='push.quiet_hours', message=message)

    def _record_completion_locked(
        self, device_id: str, item: QueueItem, *, notify: bool = True, interrupted: bool = False,
    ) -> str:
        device = self._devices.get(device_id)
        key = f'{item.id}-{item.attempt_id or "interrupted"}'
        entry = {**item.to_dict(), 'id': key, 'queue_item_id': item.id, 'device_id': device_id,
                 'device_name': device.name if device else device_id, 'finished_at': item.finished_at or now_iso()}
        destination = ''
        if notify and (notice := completion_notice(entry)):
            try:
                destination = self.notifications.destination_for(notice)
            except PushError as error:
                self._report_push_error(entry, str(error))
        self._completions[key] = {
            'entry': entry, 'history_pending': True, 'destination': destination, 'sending': False,
        }
        if notify and device and not device.safe_mode and countdown_due(entry) is not None:
            self._completions[key]['renewal_pending'] = True
        elif (notify or interrupted) and can_retry_schedule_failure(item):
            failed_at = self._clock()
            entry['occurrence_id'] = item.occurrence_id or item.group_id or item.id
            self._completions[key]['retry_failed_at'] = (
                failed_at if failed_at.tzinfo is not None else failed_at.astimezone()
            ).isoformat()
        return key

    def _drain_completions(self) -> None:
        schedules_changed = False
        with self._lock:
            if self._closed:
                return
            renewal_failed = False
            for key, completion in list(self._completions.items()):
                if failed_at := completion.pop('retry_failed_at', ''):
                    self._completion_dirty = True
                    if retry_note := self._prepare_schedule_retry_locked(completion, failed_at):
                        message, abandoned = retry_note
                        self._log_schedule_retry(completion['entry'], message, abandoned=abandoned)
                        schedules_changed |= not abandoned
                if completion.get('renewal_pending') and not renewal_failed:
                    entry = completion['entry']
                    device = self._devices.get(entry['device_id'])
                    due = countdown_due(entry)
                    try:
                        if device and device.enabled and not device.safe_mode and due is not None:
                            schedules_changed |= self.scheduler.reschedule_from_countdown(
                                device.id, QueueItem.from_dict(entry), due,
                            )
                    except OSError:
                        if not self._renewal_save_failed:
                            logger.warning('倒计时计划暂时无法保存，稍后重试', exc_info=True)
                        self._renewal_save_failed = renewal_failed = True
                    else:
                        self._renewal_save_failed = False
                        completion.pop('renewal_pending')
                        self._completion_dirty = True
                self._save_completion_history_locked(key, completion)
                if (completion['destination'] and not completion['sending'] and key not in self._queued_notices):
                    self._queue_push_locked(key, completion)
            schedules_changed |= self._prune_schedule_retries_locked()
            self._save_completion_progress_locked()
        if schedules_changed:
            self._publish_schedules()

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
        if completion_is_settled(completion):
            del self._completions[key]

    def _queue_push_locked(self, key: str, completion: dict[str, Any]) -> None:
        entry = completion['entry']
        notice = completion_notice(entry)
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
        return task_catalog()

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
                pending_count = sum(1 for item in queue_items if item.status == 'pending')
                next_runs = sorted(rules_by_dev.get(dev.id, ()))
                output.append({
                    **dev.to_dict(),
                    'worker': worker,
                    'manual_hold': deepcopy(self._manual_holds.get(dev.id)),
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
    def update_device(self, device_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._validate_device_booleans(payload)
        if self.pool.get(device_id).status_snapshot()['state'] not in ('idle', 'error'):
            raise ValueError('Stop the device before changing its configuration')
        if 'adb_path' in payload:
            payload = {**payload, 'adb_path': validate_adb_path(str(payload['adb_path']), self.workspace_dir)}
        if 'config_file' in payload:
            resolve_config_path(str(payload['config_file']), self.workspace_dir)
        # The lifecycle lock keeps this device from starting or changing meanwhile, so the
        # ADB identity query below does not need to hold the state lock.
        current = self._ensure_device(device_id)
        dev = replace(current)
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
        if dev.serial != current.serial or 'adb_path' in payload:
            dev.identity = resolve_device_identity(dev.serial, dev.adb_path, runner=self._discovery_runner)
        with self._lock:
            if device_id not in self._devices:
                raise KeyError(f'Unknown device: {device_id}')
            # Fields the queue callbacks maintain may have moved during the ADB query.
            live = self._devices[device_id]
            dev = replace(dev, last_error=live.last_error, last_error_run_id=live.last_error_run_id,
                          last_error_task=live.last_error_task, queue_loop=live.queue_loop)
            self._devices[device_id] = dev
            try:
                self._save_devices_locked()
            except BaseException:
                self._devices[device_id] = live
                raise
            devices_copy = list(self._devices.values())
            result = dev.to_dict()
            self._refresh_schedule_retries_locked()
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
        front: bool = False,
    ) -> dict[str, Any]:
        added = self.enqueue_batch(
            device_id, [{'task': task, 'times': times, 'options': options}],
            schedule_id=schedule_id, occurrence_id=occurrence_id, front=front,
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
        cut_in: bool = False,
    ) -> list[dict[str, Any]]:
        """Validate everything, then add all items with one save: all of the batch or none.

        With an occurrence_id (a schedule firing), a batch already in the queue is not added
        again; the call returns an empty list. `front` puts the batch ahead of everything still
        waiting (right after what is running).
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
            items.append(self._make_item(spec, times, options, schedule_id, occurrence_id))
        self._mark_cut_in(items, runs, cut_in)
        return self._commit_items(device_id, items, runs, occurrence_id=occurrence_id, front=front)

    @staticmethod
    def _mark_cut_in(items: list[QueueItem], runs: dict[str, dict[str, Any]], cut_in: bool) -> None:
        """Remember on each item (and on later plan rounds) that a schedule cut it in."""
        if not cut_in:
            return
        for item in items:
            item.cut_in = True
        for run in runs.values():
            run['cut_in'] = True

    def _make_item(self, spec, times, options, schedule_id: str, occurrence_id: str, *,
                   group: tuple[str, dict[str, Any]] | None = None, plan_index: int = -1) -> QueueItem:
        return QueueItem(
            id=new_id('q'), task=spec.key, task_name=spec.name,
            times=int(times) if times is not None else None,
            options=strip_retired_options(spec.key, dict(options or {})),
            status='pending', created_at=now_iso(), schedule_id=schedule_id, occurrence_id=occurrence_id,
            group_id=group[0] if group else '', group_name=group[1]['name'] if group else '',
            round=group[1]['round'] if group else 0, rounds=group[1]['rounds'] if group else 0,
            plan_index=plan_index,
        )

    def _flatten_plan_items(self, preset: QueuePreset) -> list[dict[str, Any]]:
        flat: list[dict[str, Any]] = []
        for entry in preset.items:
            find_task(str(entry.get('task') or ''))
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
            if (occurrence_id and not runs and len(items) == 1 and items[0].task == 'guild'
                    and any(item.task == 'guild' and item.status not in TERMINAL_QUEUE_STATUSES for item in queue)):
                return []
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
        now = self._clock()
        guild_due = countdown_due(item.to_dict()) if item.task == 'guild' else None
        plans.note_finished(run, item, now=now, guild_due=guild_due)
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
        entries = plans.round_entries(run, now=now, rng=self._rng)
        new_items = [self._make_item(find_task(e['task']), e.get('times'), e.get('options'),
                                     run.get('schedule_id', ''), item.occurrence_id,
                                     group=(item.group_id, run), plan_index=e['plan_index'])
                     for e in entries]
        for new_item in new_items:
            new_item.cut_in = bool(run.get('cut_in'))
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

    def _is_looping(self, device_id: str) -> bool:
        with self._lock:
            device = self._devices.get(device_id)
            return bool(device and device.queue_loop)

    def _rotate_loop_locked(self, device_id: str, item: QueueItem) -> tuple[str, str] | None:
        """Queue loop: a finished task leaves the live queue and a fresh copy waits at the end.

        Only ordinary tasks loop. Scheduled and cut-in tasks run once (their schedule adds them
        again), and tasks of a multi-round plan follow the plan's own rounds. A failure stops the
        loop, since repeating a stuck task only repeats the error; a stop keeps the loop on.
        Returns ('stop', reason) when the loop must be switched off, ('requeued', '') when a copy
        was added, or None.
        """
        device = self._devices.get(device_id)
        if device is None or not device.queue_loop:
            return None
        if item.status == 'failed':
            return ('stop', f'「{item.task_name}」执行失败，已关闭队列循环')
        if item.status not in ('done', 'skipped') or item.manual_input_required:
            return None
        if item.task == 'guild' and countdown_due(item.to_dict()) is not None:
            return None
        queue = self._queues.setdefault(device_id, [])
        stored = next((q for q in queue if q.id == item.id), item)  # keeps the live plan round count
        if stored.schedule_id or stored.occurrence_id or stored.cut_in:
            return None
        if stored.task in INTERNAL_TASK_KEYS or (stored.group_id and stored.rounds != 1):
            return None
        spec = find_task(item.task)
        if spec is None:
            return None
        options = {key: value for key, value in item.options.items() if key != 'rest_s'}
        copy = self._make_item(spec, item.times, options, '', '')
        queue[:] = [q for q in queue if q.id != item.id]
        queue.append(copy)
        return ('requeued', '')

    def set_queue_loop(self, device_id: str, enabled: bool) -> dict[str, Any]:
        """Turn the queue loop on or off; turning it off lets the current tasks finish once."""
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self._lock:
            device = self._devices.get(device_id)
            if device is None:
                raise KeyError(f'Unknown device: {device_id}')
            if device.queue_loop != enabled:
                device.queue_loop = enabled
                try:
                    self._save_devices_locked()
                except BaseException:
                    device.queue_loop = not enabled
                    raise
            result = device.to_dict()
        self.broadcaster.publish({'type': 'devices_updated'})
        return result

    @staticmethod
    def _reset_queue_attempt(target: QueueItem) -> None:
        spec = find_task(target.task)
        target.task, target.task_name = spec.key, spec.name
        target.status = 'pending'
        target.attempt_id = ''
        target.run_id = ''
        target.completed = 0
        target.progress_target = None
        target.confirmed_challenge = None
        target.run_parameters = None
        target.result = None
        target.error = ''
        target.report_path = ''
        target.started_at = ''
        target.finished_at = ''

    @classmethod
    def _reset_queue_item(cls, target: QueueItem) -> None:
        cls._reset_queue_attempt(target)
        # A manual replay is independent from its original plan/schedule occurrence.
        target.group_id = target.group_name = target.schedule_id = target.occurrence_id = ''
        target.schedule_retry_attempt = 0
        target.cut_in = False
        target.round = target.rounds = 0
        target.plan_index = -1
        target.options.pop('rest_s', None)

    @contextmanager
    def _queue_edit(self, device_id: str) -> Iterator[_QueueEdit]:
        """One user edit of a device queue and the plan runs: all of it is saved, or none.

        The body changes `self._queues[device_id]` and `self._plan_runs` freely. On success the
        queues are saved and published once and `edit.snapshot` holds the saved queue; on any
        error both are restored to what they were.
        """
        with self._lock:
            old_queue = deepcopy(self._queues.setdefault(device_id, []))
            old_runs = deepcopy(self._plan_runs)
            edit = _QueueEdit()
            try:
                yield edit
                edit.snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                self._queues[device_id], self._plan_runs = old_queue, old_runs
                raise
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': edit.snapshot})

    def _queue_item_locked(self, device_id: str, item_id: str) -> QueueItem:
        target = next((item for item in self._queues.get(device_id, ()) if item.id == item_id), None)
        if target is None:
            raise KeyError(f'Unknown queue item: {item_id}')
        return target

    def update_queue_item(self, device_id: str, item_id: str, patch: dict[str, Any]) -> list[dict[str, Any]]:
        """Edit an unclaimed item and its future loop slot, without changing global settings."""
        self._ensure_device(device_id)
        fields = set(patch) - {'expected_status'}
        if not fields or fields - {'task', 'times', 'options'}:
            raise ValueError('仅支持修改任务类型、执行次数和任务选项')
        expected_status = patch.get('expected_status')
        if 'expected_status' in patch and expected_status not in QUEUE_STATUSES:
            raise ValueError('无效的任务状态')
        with self._lock:
            target = self._queue_item_locked(device_id, item_id)
            if expected_status is not None and target.status != expected_status:
                raise QueueEditConflict('任务状态已变化，请关闭窗口后重新打开任务。')
            if target.status in ('running', 'paused'):
                raise ValueError('运行中或已暂停的任务请先停止再修改')
            spec = find_task(patch.get('task', target.task))
            times = patch.get('times', target.times)
            validate_task_times(spec.key, times)
            options = validate_task_options(spec.key, patch.get('options'))
            with self._queue_edit(device_id) as edit:
                queue = self._queues[device_id]
                if target.status in TERMINAL_QUEUE_STATUSES:
                    self._reset_queue_item(target)
                    queue.remove(target)
                    queue.append(target)
                if spec.key != target.task:
                    target.options = {}  # do not carry another task's options/rest into it
                if 'options' in patch:
                    for key in task_option_keys(spec.key):
                        target.options.pop(key, None)
                    target.options.update(options)
                target.task, target.task_name, target.times = spec.key, spec.name, times
                run = self._plan_runs.get(target.group_id)
                if run and 0 <= target.plan_index < len(run['items']):
                    run['items'][target.plan_index] = {
                        'task': spec.key, 'times': times,
                        'options': {k: v for k, v in target.options.items() if k != 'rest_s'},
                    }
        return edit.snapshot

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
            with self._queue_edit(device_id) as edit:
                queue = self._queues[device_id]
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
        return edit.snapshot

    def end_queue_loops(self, device_id: str) -> list[dict[str, Any]]:
        """Finish this round, without generating any further rounds."""
        self._ensure_device(device_id)
        with self._queue_edit(device_id) as edit:
            queue = self._queues[device_id]
            groups = {q.group_id for q in queue if q.status not in TERMINAL_QUEUE_STATUSES}
            for group in groups:
                self._plan_runs.pop(group, None)
            for q in queue:
                if q.group_id in groups and q.group_id:
                    q.rounds = q.round
        return edit.snapshot

    def remove_queue_item(self, device_id: str, item_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            target = self._queue_item_locked(device_id, item_id)
            if target.status in ('running', 'paused'):
                raise ValueError('运行中或已暂停的任务请先停止或跳过')
            with self._queue_edit(device_id) as edit:
                self._queues[device_id] = [item for item in self._queues[device_id] if item.id != item_id]
                if target.group_id and target.status not in TERMINAL_QUEUE_STATUSES:
                    self._plan_runs.pop(target.group_id, None)   # removing a waiting task ends the plan's loop
        return edit.snapshot

    def reorder_queue(self, device_id: str, ordered_ids: list[str]) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._queue_edit(device_id) as edit:
            queue = self._queues[device_id]
            by_id = {item.id: item for item in queue}
            reordered = [item for item in queue if item.status in ('running', 'paused')]
            seen = {item.id for item in reordered}
            for item_id in ordered_ids:
                item = by_id.get(item_id)
                if item is not None and item.id not in seen:
                    reordered.append(item)
                    seen.add(item.id)
            reordered.extend(item for item in queue if item.id not in seen)
            self._queues[device_id] = reordered
        return edit.snapshot

    def prioritize_queue_item(self, device_id: str, item_id: str) -> list[dict[str, Any]]:
        return self.move_queue_item(device_id, item_id, 1)

    def move_queue_item(self, device_id: str, item_id: str, position: int) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            target = self._queue_item_locked(device_id, item_id)
            if target.status != 'pending':
                raise ValueError('只有待执行任务可以调整位置')
            queue = self._queues[device_id]
            pending = [item for item in queue if item.status == 'pending']
            if type(position) is not int or not 1 <= position <= len(pending):
                raise ValueError(f'请输入 1 到 {len(pending)} 之间的待执行位置')
            if pending[position - 1] is target:
                return [item.to_dict() for item in queue]
            with self._queue_edit(device_id) as edit:
                pending.remove(target)
                pending.insert(position - 1, target)
                waiting = iter(pending)
                self._queues[device_id] = [next(waiting) if item.status == 'pending' else item for item in queue]
        return edit.snapshot

    def clear_queue(self, device_id: str, *, only_finished: bool = False) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._queue_edit(device_id) as edit:
            queue = self._queues[device_id]
            if only_finished:
                kept = [item for item in queue if item.status not in TERMINAL_QUEUE_STATUSES]
            else:
                kept = [item for item in queue if item.status in ('running', 'paused')]
            kept_ids = {item.id for item in kept}
            for item in queue:
                if item.group_id and (not only_finished or (item.id not in kept_ids and item.status not in TERMINAL_QUEUE_STATUSES)):
                    self._plan_runs.pop(item.group_id, None)
            self._queues[device_id] = kept
        return edit.snapshot

    def retry_queue_item(self, device_id: str, item_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            target = self._queue_item_locked(device_id, item_id)
            if target.status not in TERMINAL_QUEUE_STATUSES:
                raise ValueError('只有已结束的任务可以重新运行')
            with self._queue_edit(device_id) as edit:
                queue = self._queues[device_id]
                self._reset_queue_item(target)
                queue.remove(target)
                queue.append(target)
        return edit.snapshot

    def queue_remaining(self, device_id: str, item_id: str, result_id: str) -> dict[str, Any]:
        """Append the unfinished count from a specific result, once while its copy is in the queue."""
        self._ensure_device(device_id)
        if not isinstance(result_id, str) or not result_id:
            raise ValueError('缺少原任务结果，请重新打开运行结果。')
        with self._lock:
            queue = self._queues.get(device_id, [])
            source = next((item for item in queue if item.id == item_id), None)
            if source is None:
                raise KeyError(f'Unknown queue item: {item_id}')
            if result_id != (source.attempt_id or source.run_id or source.finished_at):
                raise QueueEditConflict('任务结果已变化，请重新打开运行结果。')
            manually_skipped = source.status == 'skipped' and source.error == 'skipped by user'
            if (source.status not in ('failed', 'cancelled') and not manually_skipped) or source.task not in REMAINING_QUEUE_KEYS:
                raise ValueError('该任务结果无法按剩余次数入队。')
            recorded = source.run_parameters
            target = source.progress_target
            if target is None:
                recorded_times = recorded['times'] if recorded else None
                target = recorded_times or source.times
            details = (source.result or {}).get('details')
            goal_met = isinstance(details, dict) and details.get('goal_met') is True
            if target is None or not 0 < source.completed < target or goal_met:
                raise ValueError('任务没有可确认的剩余次数。')
            # A retry after a lost response and a second client both identify the same queued copy.
            suffix = uuid5(NAMESPACE_URL, f'yys-maaplus/queue/{device_id}/{item_id}/remaining/{result_id}').hex
            pending_id = f'q-{suffix}'
            existing = next((item for item in queue if item.id == pending_id), None)
            if existing is not None:
                if existing.status in TERMINAL_QUEUE_STATUSES:
                    raise QueueEditConflict('剩余任务已有运行结果，请在队列的「已结束」中查看。')
                return existing.to_dict()
            keys = task_option_keys(source.task)
            saved_options = {**source.options, **(recorded['options'] if recorded else {})}
            options = validate_task_options(source.task, {key: value for key, value in saved_options.items() if key in keys})
            item = self._make_item(find_task(source.task), target - source.completed, options, '', '')
            item.id = pending_id
            added, = self._commit_items(device_id, [item], {}, occurrence_id='', front=False)
            return added

    def list_presets(self) -> list[dict[str, Any]]:
        with self._lock:
            return [preset.to_dict() for preset in self._presets.values()]

    def save_preset(self, name: str, items: list[dict[str, Any]], *, preset_id: str = '',
                    rounds: int = 1, rest: bool = False, description: str = '') -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError('预设名称不能为空')
        if not items:
            raise ValueError('请添加至少一项任务')
        if type(rounds) is not int or rounds < 1:
            raise ValueError('循环轮数必须是正整数')
        if type(rest) is not bool:
            raise ValueError('rest must be boolean')
        normalized_items = plans.validate_preset_items(items)
        pid = preset_id.strip() or new_id('preset')
        with self._lock:
            previous = self._presets.get(pid)
            preset = QueuePreset(id=pid, name=clean_name, items=normalized_items,
                                 created_at=previous.created_at if previous else now_iso(),
                                 rounds=rounds, rest=rest, description=str(description or '')[:300])
            self._presets[pid] = preset
            try:
                self._save_queues_locked()
            except Exception:
                if previous is None:
                    self._presets.pop(pid)
                else:
                    self._presets[pid] = previous
                raise
            self.broadcaster.publish({'type': 'presets_updated', 'presets': self.list_presets()})
            self._refresh_schedule_retries_locked()
            if self.scheduler.sync_preset_rule_names(pid, clean_name, old_name=previous.name if previous else ''):
                self._publish_schedules()
        return preset.to_dict()

    def delete_preset(self, preset_id: str) -> None:
        with self._lock:
            if preset_id not in self._presets:
                raise KeyError(f'Unknown preset: {preset_id}')
            for rule in self.scheduler.list_state()['rules']:
                if rule['target_type'] == 'preset' and rule['target_key'] == preset_id:
                    raise ValueError(f'定时「{rule["name"]}」引用了这个方案。请先修改或删除该定时。')
            previous = self._presets
            self._presets = {key: preset for key, preset in previous.items() if key != preset_id}
            try:
                self._save_queues_locked()
            except Exception:
                self._presets = previous
                raise
            self.broadcaster.publish({'type': 'presets_updated', 'presets': self.list_presets()})

    def apply_preset(self, device_id: str, preset_id: str, *, occurrence_id: str = '',
                     front: bool = False, schedule_id: str = '', cut_in: bool = False) -> list[dict[str, Any]]:
        """Queue the first round of a plan; later rounds follow as each round ends."""
        self._ensure_device(device_id)
        with self._lock:
            preset = self._presets.get(preset_id)
            if preset is None:
                raise KeyError(f'Unknown preset: {preset_id}')
        runs: dict[str, dict[str, Any]] = {}
        items = self._open_run(runs, preset, device_id, rounds=preset.rounds, schedule_id=schedule_id,
                               occurrence_id=occurrence_id)
        self._mark_cut_in(items, runs, cut_in)
        return self._commit_items(device_id, items, runs, occurrence_id=occurrence_id, front=front)

    # --- Controls & Screenshots ---

    def _has_runnable_items(self, device_id: str) -> bool:
        with self._lock:
            return device_id not in self._manual_holds and any(
                item.status == 'pending' for item in self._queues.get(device_id, ()))

    def start_device(self, device_id: str, *, manual_run_id: str | None = None) -> dict[str, Any]:
        if manual_run_id is None:
            return self._start_verified_device(device_id, None, None)
        checked_device = self._ensure_device(device_id)
        with self._lock:
            hold = self._manual_holds.get(device_id)
            if not hold or manual_run_id != hold['run_id']:
                raise QueueEditConflict('待手动处理的记录已更新，请刷新设备状态')
            if not checked_device.enabled:
                raise ValueError('设备已禁用，请先启用设备')
        # Screen capture can wait on ADB. Let controls on other devices run during the check.
        with self.pool.get(device_id).check_manual_resume() as observation:
            return self._start_verified_device(device_id, manual_run_id, checked_device, observation)

    @serialized_lifecycle
    def _start_verified_device(self, device_id: str, manual_run_id: str | None,
                               checked_device: DeviceConfig | None,
                               observation: ManualResumeCheck | None = None) -> dict[str, Any]:
        device = self._ensure_device(device_id)
        worker = self.pool.get(device_id)
        state = worker.status_snapshot()
        with self._lock:
            hold = self._manual_holds.get(device_id)
            if hold and manual_run_id is None:
                return state
            if manual_run_id is not None:
                if not hold or manual_run_id != hold['run_id']:
                    raise QueueEditConflict('待手动处理的记录已更新，请刷新设备状态')
                if (checked_device is None or (device.serial, device.adb_path, device.identity)
                        != (checked_device.serial, checked_device.adb_path, checked_device.identity)):
                    raise QueueEditConflict('设备配置已更新，请重新核对画面')
                if state['state'] not in ('idle', 'error'):
                    raise QueueEditConflict('设备正在结束当前任务，请稍候再继续')
                if not device.enabled:
                    raise ValueError('设备已禁用，请先启用设备')
                if observation is not None and observation.reason:
                    raise QueueEditConflict(observation.reason)
                del self._manual_holds[device_id]
                try:
                    self._save_queues_locked()
                except Exception:
                    self._manual_holds[device_id] = hold
                    raise
                self._publish_manual_hold_locked(device_id)
        if hold:
            if not self._has_runnable_items(device_id):
                return state
            # The worker emits idle as it leaves the previous run.
            worker.join(timeout=0.5)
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
            index = next((i for i, item in enumerate(queue) if item.status == 'pending'), None)
            if index is None:
                return {'skipped': False, 'mode': 'empty'}
            with self._queue_edit(device_id):
                skipped = replace(queue[index], status='skipped', error='skipped by user', finished_at=now_iso())
                queue[index] = skipped
                # When this was the last open task of a plan round, the next round takes its place.
                plan_note = self._advance_plan_locked(device_id, skipped)
        if plan_note:
            self.log_store.append(device_id, level=plan_note[0], logger_name='yys.console', kind='step',
                                  event='plan.round', task=plan_note[1], message=plan_note[2])
        return {'skipped': True, 'mode': 'pending', 'item': skipped.to_dict()}

    @serialized_lifecycle
    def start_all(self) -> list[str]:
        with self._lock:
            devices = list(self._devices.values())
        return self.pool.start_all(devices, self._has_runnable_items)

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

    def send_device_input(self, device_id: str, gesture: DeviceInput) -> dict[str, Any]:
        self._ensure_device(device_id)
        return self.pool.get(device_id).send_input(gesture)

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

    # --- Schedules ---

    def _schedule_retries_used_locked(self, entry: dict[str, Any]) -> int:
        return max(self._schedule_retry_counts.get(entry['occurrence_id'], 0), entry['schedule_retry_attempt'])

    def _retry_preset_signature_locked(self, rule: ScheduleRule) -> str | None:
        if rule.target_type == 'task':
            return ''
        preset = self._presets.get(rule.target_key)
        if preset is None:
            return None
        params = json.dumps((preset.items, preset.rounds, preset.rest), sort_keys=True)
        return sha256(params.encode('utf-8')).hexdigest()

    def _retry_refusal_locked(
        self, entry: dict[str, Any], rule: ScheduleRule | None, retry: dict[str, Any],
    ) -> str:
        if rule is None:
            return '规则已删除'
        if not rule.enabled:
            return '规则已停用'
        if rule.device_id != entry['device_id'] or rule.retry_revision != retry['revision']:
            return '规则的目标、参数或重试设置已变更'
        signature = self._retry_preset_signature_locked(rule)
        if signature is None or signature != retry['preset_signature']:
            return '方案已移除或参数已变更'
        device = self._devices.get(rule.device_id)
        if device is None or not device.enabled:
            return '设备已禁用或移除'
        if device.safe_mode:
            return '设备处于安全模式'
        if device.id in self._manual_holds:
            return '设备待手动处理'
        source = next((item for item in self._queues.get(device.id, ()) if item.id == entry['queue_item_id']
                       and item.attempt_id == entry['attempt_id'] and item.schedule_id == rule.id
                       and item.status == 'failed'), None)
        if source is None:
            return '失败的队列项已移除或手动重跑'
        if ((source.task, source.times) != (entry['task'], entry['times'])
                or source.options != strip_retired_options(source.task, entry['options'])):
            return '失败队列项的参数已变更'
        if self._schedule_retries_used_locked(entry) >= rule.retry_limit:
            return f'已用完 {rule.retry_limit} 次重试'
        try:
            normal_at = parse_iso_dt(rule.next_run_at)
            if normal_at and normal_at.timestamp() < datetime.fromisoformat(retry['next_at']).timestamp():
                return '下一次正常触发早于重试时间'
        except (ValueError, OverflowError, OSError):
            return '规则的下次时间无效'
        return ''

    def _log_schedule_retry(self, entry: dict[str, Any], message: str, *, abandoned: bool = False) -> None:
        self.log_store.append(
            entry['device_id'], level='WARNING' if abandoned else 'INFO', logger_name=__name__, kind='step',
            event='schedule.retry_abandoned' if abandoned else 'schedule.retry', task=entry['task_name'],
            message=f'定时任务「{entry["task_name"]}」{message}',
        )

    def _prepare_schedule_retry_locked(
        self, completion: dict[str, Any], failed_at_iso: str,
    ) -> tuple[str, bool] | None:
        failed_at = datetime.fromisoformat(failed_at_iso)
        entry = completion['entry']
        rule = self.scheduler.get_rule(entry['schedule_id'])
        if rule is None or not rule.retry_limit:
            return None
        used = self._schedule_retries_used_locked(entry)
        # Waiting failures reserve slots without counting as delivered retries for backoff.
        reserved = sum(1 for row in self._completions.values()
                       if row.get('retry') and row['entry']['occurrence_id'] == entry['occurrence_id'])
        if used < rule.retry_limit <= used + reserved:
            return f'放弃重试（本次触发的 {rule.retry_limit} 次重试已有安排）', True
        delay = retry_delay_minutes(rule.retry_delay_minutes, used)
        try:
            next_at = datetime.fromtimestamp(failed_at.timestamp() + delay * 60, failed_at.tzinfo)
        except (ValueError, OverflowError, OSError):
            return '放弃重试（失败时间无效）', True
        retry = {
            'next_at': next_at.isoformat(),
            'revision': rule.retry_revision,
            'preset_signature': self._retry_preset_signature_locked(rule),
        }
        if reason := self._retry_refusal_locked(entry, rule, retry):
            return f'放弃重试（{reason}）', True
        completion['retry'] = retry
        return f'失败，将在 {delay} 分钟后重试（第 {used + reserved + 1}/{rule.retry_limit} 次）', False

    def _abandon_schedule_retry_locked(self, key: str, completion: dict[str, Any], reason: str) -> None:
        completion.pop('retry')
        if completion_is_settled(completion):
            del self._completions[key]
        self._completion_dirty = True
        self._log_schedule_retry(completion['entry'], f'放弃重试（{reason}）', abandoned=True)

    def _prune_schedule_retries_locked(self) -> bool:
        changed = False
        for key, completion in list(self._completions.items()):
            if retry := completion.get('retry'):
                entry = completion['entry']
                rule = self.scheduler.get_rule(entry['schedule_id'])
                if reason := self._retry_refusal_locked(entry, rule, retry):
                    self._abandon_schedule_retry_locked(key, completion, reason)
                    changed = True
        return changed

    def _poll_schedules(self) -> None:
        self._drain_completions()
        now = self._clock().timestamp()
        with self._lock:
            due = sorted(
                ((datetime.fromisoformat(retry['next_at']).timestamp(), key)
                 for key, completion in self._completions.items() if (retry := completion.get('retry'))),
                key=lambda candidate: candidate[0],
            )
        for next_at, key in due:
            if next_at > now:
                break
            self._enqueue_schedule_retry(key)

    @serialized_lifecycle
    def _enqueue_schedule_retry(self, key: str) -> None:
        with self._lock:
            completion = self._completions.get(key)
            if completion is None or not (retry := completion.get('retry')):
                return
            entry = completion['entry']
            rule = self.scheduler.get_rule(entry['schedule_id'])
            if reason := self._retry_refusal_locked(entry, rule, retry):
                self._abandon_schedule_retry_locked(key, completion, reason)
                self._save_completion_progress_locked()
                self._publish_schedules()
                return
            device_id = rule.device_id
            try:
                spec = find_task(entry['task'])
                times = entry['times']
                validate_task_times(spec.key, times)
                options = strip_retired_options(spec.key, entry['options'])
                rest = options.pop('rest_s', None)
                options = validate_task_options(spec.key, options)
                if type(rest) is int and rest > 0:
                    options['rest_s'] = rest
            except (TypeError, ValueError, AttributeError) as exc:
                self._abandon_schedule_retry_locked(key, completion, f'任务参数无效：{exc}')
                self._save_completion_progress_locked()
                self._publish_schedules()
                return
            occurrence_id = entry['occurrence_id']
            item = self._make_item(spec, times, options, rule.id, occurrence_id)
            item.schedule_retry_attempt = self._schedule_retries_used_locked(entry) + 1
            item.cut_in = rule.cut_in
            # Retire the wait in the same queue snapshot that adds the new item.
            completion.pop('retry')
            if completion_is_settled(completion):
                del self._completions[key]
            previous_counts = self._schedule_retry_counts
            self._schedule_retry_counts = {**previous_counts, occurrence_id: item.schedule_retry_attempt}
            try:
                added, = self._commit_items(device_id, [item], {}, occurrence_id='',
                                            front=rule.cut_in or self._is_looping(device_id))
            except BaseException as exc:
                self._schedule_retry_counts = previous_counts
                completion['retry'] = retry
                self._completions[key] = completion
                if not isinstance(exc, OSError):
                    raise
                self._report_completion_save_failure()
                return
            self._publish_schedules()
        try:
            if rule.cut_in and rule.target_type == 'task':
                self._interrupt_with_queued_item(device_id, added)
            if rule.auto_start:
                self.start_device(device_id)
        except Exception as exc:
            self._log_schedule_retry(entry, f'已重新入队，自动开始失败（{exc}）')

    def _drop_rules_of_removed_tasks(self) -> None:
        """Remove obsolete schedule targets, strip retired options, and sync preset rule names."""
        for rule in self.scheduler.list_state()['rules']:
            if rule['target_type'] == 'preset':
                with self._lock:
                    preset = self._presets.get(rule['target_key'])
                if preset is not None:
                    self.scheduler.sync_preset_rule_names(preset.id, preset.name)
                continue
            if rule['target_type'] != 'task':
                continue
            if not _known_task(rule['target_key']):
                logger.warning('删除指向已移除任务的定时计划: %s (%s)', rule['name'], rule['target_key'])
                self.scheduler.delete_rule(rule['id'])
                continue
            options = rule.get('options')
            if isinstance(options, dict) and (kept := strip_retired_options(rule['target_key'], options)) != options:
                logger.warning('定时计划「%s」移除已下线的任务选项', rule['name'])
                self.scheduler.replace_rule_options(rule['id'], kept)

    def _occurrence_delivered(self, occurrence_id: str) -> bool:
        with self._lock:
            return any(item.occurrence_id == occurrence_id
                       for queue in self._queues.values() for item in queue)

    def _cut_in(self, device_id: str, entry: dict[str, Any], *, schedule_id: str, occurrence_id: str) -> None:
        """Put one task ahead of everything waiting and, if a task is running, run it inside that run."""
        added = self.enqueue_batch(device_id, [entry], schedule_id=schedule_id,
                                   occurrence_id=occurrence_id, front=True, cut_in=True)
        if added:
            self._interrupt_with_queued_item(device_id, added[0])

    def _interrupt_with_queued_item(self, device_id: str, expected: dict[str, Any]) -> None:
        try:
            worker = self.pool.get(device_id)
        except KeyError:
            return
        worker.interrupt(expected['task'], lambda run_id: self._claim_pending(device_id, expected, run_id=run_id),
                         times=expected['times'], options=expected['options'])

    def _handle_schedule_trigger(self, rule: ScheduleRule, occurrence_id: str = '') -> None:
        # While the queue loops it never runs dry, so an ordinary scheduled task would wait a
        # whole cycle at the end: put it next instead. Scheduled tasks never join the loop.
        looping = self._is_looping(rule.device_id)
        if rule.cut_in and rule.target_type == 'preset':
            # A preset is several tasks: it goes to the front of the queue as a block.
            self.apply_preset(rule.device_id, rule.target_key, occurrence_id=occurrence_id, front=True,
                              schedule_id=rule.id, cut_in=True)
        elif rule.cut_in:
            self._cut_in(rule.device_id, {'task': rule.target_key, 'times': rule.times, 'options': rule.options},
                         schedule_id=rule.id, occurrence_id=occurrence_id)
        elif rule.target_type == 'preset':
            self.apply_preset(rule.device_id, rule.target_key, occurrence_id=occurrence_id, front=looping,
                              schedule_id=rule.id)
        else:
            self.enqueue(
                rule.device_id,
                task=rule.target_key,
                times=rule.times,
                options=rule.options,
                schedule_id=rule.id,
                occurrence_id=occurrence_id,
                front=looping,
            )
        if rule.auto_start:
            self.start_device(rule.device_id)

    def _claim_pending(self, device_id: str, expected: dict[str, Any], *, run_id: str) -> QueueItem | None:
        """Take one specific waiting item out of the queue order (it is about to run as a cut-in)."""
        with self._lock:
            if device_id in self._manual_holds:
                return None
            queue = self._queues.get(device_id, [])
            for index, item in enumerate(queue):
                if item.id == expected['id'] and item.status == 'pending':
                    if (item.task, item.times, item.options) != (expected['task'], expected['times'], expected['options']):
                        return None
                    for host_index, host in enumerate(queue):
                        if host.run_id == run_id and host.status in ('running', 'paused'):
                            # Publish both changes together so the device only has one running item.
                            queue[host_index] = replace(host, status='paused')
                            try:
                                return self._claim_item_locked(device_id, index, run_id=run_id)
                            except BaseException:
                                queue[host_index] = host
                                raise
                    return None
        return None

    def _schedule_retry_states_locked(self) -> dict[str, dict[str, Any]]:
        states: dict[str, dict[str, Any]] = {}
        for completion in self._completions.values():
            if not (retry := completion.get('retry')):
                continue
            entry = completion['entry']
            rule = self.scheduler.get_rule(entry['schedule_id'])
            if self._retry_refusal_locked(entry, rule, retry):
                continue
            current = states.get(rule.id)
            if current is None or datetime.fromisoformat(retry['next_at']) < datetime.fromisoformat(current['next_at']):
                states[rule.id] = {
                    'attempt': self._schedule_retries_used_locked(entry) + 1,
                    'limit': rule.retry_limit,
                    'next_at': retry['next_at'],
                }
        return states

    def list_schedules(self) -> dict[str, Any]:
        with self._lock:
            state = self.scheduler.list_state()
            retries = self._schedule_retry_states_locked()
            for rule in state['rules']:
                rule['retry'] = retries.get(rule['id'])
            return state

    def _publish_schedules(self) -> None:
        self.broadcaster.publish({'type': 'schedules_updated', 'schedules': self.list_schedules()})

    def _refresh_schedule_retries_locked(self) -> None:
        if self._prune_schedule_retries_locked():
            self._save_completion_progress_locked()
            self._publish_schedules()

    def upsert_schedule(self, payload: dict[str, Any]) -> dict[str, Any]:
        for name in ('enabled', 'auto_start', 'cut_in'):
            if name in payload and type(payload[name]) is not bool:
                raise ValueError(f'{name} must be boolean')
        validate_task_times('', payload.get('times'))
        rule_id = str(payload.get('id') or '').strip() or new_id('sched')
        use_cut_in_default = 'cut_in' not in payload
        with self._lock:
            self._ensure_device(str(payload.get('device_id') or ''))
            previous = self.scheduler.get_rule(rule_id)
            limit = payload.get('retry_limit', previous.retry_limit if previous else 0)
            delay = payload.get('retry_delay_minutes', previous.retry_delay_minutes if previous else 5)
            validate_schedule_retry_settings(limit, delay)
            rule = ScheduleRule.from_dict({**payload, 'id': rule_id, 'options': {},
                                           'retry_limit': limit, 'retry_delay_minutes': delay})
            if rule.target_type == 'preset':
                validate_task_options('', payload.get('options'))
                if rule.target_key not in self._presets:
                    raise ValueError(f'未知预设: {rule.target_key}')
                default_cut_in = False
            else:
                spec = find_task(rule.target_key)
                if spec.key in INTERNAL_TASK_KEYS:
                    raise ValueError(f'「{spec.name}」请在设置中执行，不能设为定时计划')
                validate_task_times(spec.key, rule.times)
                rule.options = validate_task_options(spec.key, payload.get('options'))
                default_cut_in = spec.key in DEFAULT_CUT_IN_KEYS
            saved = self.scheduler.upsert_rule(rule, default_cut_in=default_cut_in if use_cut_in_default else None)
            self._refresh_schedule_retries_locked()
            return {**saved.to_dict(), 'retry': self._schedule_retry_states_locked().get(rule_id)}

    def set_schedule_enabled(self, rule_id: str, enabled: bool) -> dict[str, Any]:
        with self._lock:
            saved = self.scheduler.set_rule_enabled(rule_id, enabled)
            self._refresh_schedule_retries_locked()
            return {**saved, 'retry': self._schedule_retry_states_locked().get(rule_id)}

    def delete_schedule(self, rule_id: str) -> None:
        with self._lock:
            self.scheduler.delete_rule(rule_id)
            self._refresh_schedule_retries_locked()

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

    @serialized_config
    def get_config(self, *, device_id: str = '', config_file: str = '') -> dict[str, Any]:
        path = self._config_path_for(device_id=device_id, config_file=config_file)
        return read_config_view(path, fallback_dir=self.workspace_dir)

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
            raw_toml = render_form_patch(path, patch or {}, fallback_dir=self.workspace_dir)
        settings = validate_toml_text(raw_toml, path)
        validate_adb_path(settings.device.adb_path, self.workspace_dir)
        result = save_raw_toml(path, raw_toml, confirmed=confirmed)
        if result['saved']:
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

    # --- Backup & Migration ---

    def export_backup(self, *, include_secrets: bool = False) -> tuple[bytes, str]:
        with (self._config_lock, self._lock, self.scheduler.locked_rules() as rules,
              self.notifications.locked_settings()):
            files = backup.make_export(
                self.workspace_dir, devices=self._devices, presets=self._presets, schedules=rules,
                ui=self.get_ui_config(), push=self.notifications.config_snapshot(), include_secrets=include_secrets,
            )
        return backup.pack_export(files, include_secrets=include_secrets)

    def import_backup(self, content: bytes, *, dry_run: bool = False, mode: str = 'merge',
                      categories: list[str] | None = None) -> dict[str, Any]:
        archive = backup.read_archive(content)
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

    # --- History & Logs ---

    def list_history(self, *, limit: int = 100, task: str = '', device_id: str = '') -> list[dict[str, Any]]:
        return scan_run_history(self.workspace_dir, limit=limit, task=task, device_id=device_id)

    def list_device_history(self, device_id: str) -> list[dict[str, Any]]:
        """Read saved queue results without walking the run or screenshot directories."""
        self._ensure_device(device_id)
        return [{**QueueItem.from_dict(entry).to_dict(), 'archived': True}
                for entry in self._queue_history_entries(device_id)
                if entry.get('status') in TERMINAL_QUEUE_STATUSES and entry.get('id') and entry.get('task')]

    def list_history_stats(self, *, days: int, device_id: str = '') -> dict[str, Any]:
        if device_id:
            self._ensure_device(device_id)
        return aggregate_history_stats(self._queue_history_entries(device_id), days=days, device_id=device_id,
                                       now=self._clock(), to_local=lambda value: value.astimezone())

    def _queue_history_entries(self, device_id: str) -> list[dict[str, Any]]:
        with self._lock:
            pending = {
                key: completion['entry'] for key, completion in self._completions.items()
                if completion['history_pending'] and (not device_id or completion['entry']['device_id'] == device_id)
            }
        saved = (entry for entry in load_queue_history(self.workspace_dir)
                 if (not device_id or entry.get('device_id') == device_id)
                 and (not isinstance(entry.get('id'), str) or entry['id'] not in pending))
        return [*reversed(pending.values()), *saved]

    def _owns_run(self, device_id: str, run_id: str) -> bool:
        if not run_id:
            return False
        with self._lock:
            if any(item.run_id == run_id for item in self._queues.get(device_id, ())):
                return True
            if any(completion['entry']['device_id'] == device_id and completion['entry']['run_id'] == run_id
                   for completion in self._completions.values()):
                return True
        return any(row.get('device_id') == device_id and row.get('run_id') == run_id
                   for row in load_queue_history(self.workspace_dir))

    def get_failure_image(self, device_id: str, run_id: str, report_id: str, image_index: int | None = None) -> Path | None:
        self._ensure_device(device_id)
        if self._owns_run(device_id, run_id):
            return resolve_failure_image(self.workspace_dir, run_id, report_id, image_index)
        return None

    def get_failure_images(self, device_id: str, run_id: str, report_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        if not self._owns_run(device_id, run_id):
            return []
        return [{'index': frame.index, 'roles': frame.roles}
                for frame in list_failure_images(self.workspace_dir, run_id, report_id)]

    def query_logs(self, device_id: str, *, archive: bool = False, **filters: Any) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        if not archive:
            return self.log_store.query(device_id, **filters)
        run_id = str(filters.get('run_id') or '').strip()
        if self._owns_run(device_id, run_id):
            return filter_log_entries(load_archived_run_logs(self.workspace_dir, device_id, run_id), **filters)
        return []

    def clear_logs(self, device_id: str) -> None:
        self._ensure_device(device_id)
        self.log_store.clear(device_id)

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
