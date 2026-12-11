"""Loading, validating, and restoring persisted console state."""
from __future__ import annotations

from .. import plans
from ...profiles import DAILY_COLLECTION_PLAN
from ...tasks import find_task, strip_retired_options
from ..completions import load_completion
from ..history import load_queue_history
from ..models import (
    DeviceConfig, MAX_SCHEDULE_RETRIES, QueueItem, QueuePreset, TERMINAL_QUEUE_STATUSES, now_iso,
    read_json
)
from dataclasses import replace
from typing import Any
import sqlite3
from .common import DEFAULT_PRESETS, RETIRED_PRESET_IDS, _known_task, logger


class StateService:
    def _load_devices(self) -> None:
        raw = read_json(self._devices_path, {'devices': []}, quarantine=True)
        raw_devices = raw.get('devices')
        with self._lock:
            self._devices = {}
            for item in (raw_devices if isinstance(raw_devices, list) else []):
                try:
                    dev = DeviceConfig.from_dict(item)
                except (KeyError, TypeError, AttributeError, ValueError):
                    logger.error('忽略无法读取的设备记录: %r', item)
                    continue
                self._devices[dev.id] = dev

    def _load_and_recover_queues(self) -> None:
        raw = read_json(self._queues_path, {'queues': {}, 'presets': DEFAULT_PRESETS}, quarantine=True)
        recovered = False
        interrupted: list[tuple[str, QueueItem]] = []
        with self._lock:
            self._progress_generation = str(raw.get('progress_generation') or '')
            turns = raw.get('account_turns', {})
            self._account_turns = {dev: {key: value for key, value in rows.items() if type(value) is int}
                                   for dev, rows in turns.items() if isinstance(rows, dict)} if isinstance(turns, dict) else {}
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
                except (sqlite3.Error, OSError, ValueError):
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
                    if item.squad_id and item.status == 'pending':
                        item.status = 'cancelled'
                        item.error = '控制台已重启，请重新发起协作组队'
                        item.finished_at = now_iso()
                        recovered = True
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

            for dev_id in self._queues:
                if self._archive_old_queue_items_locked(dev_id):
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
            if not raw.get('daily_collection_seeded') and DAILY_COLLECTION_PLAN['id'] not in self._presets:
                preset = QueuePreset.from_dict(DAILY_COLLECTION_PLAN)
                self._presets[preset.id] = preset
                recovered = True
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

    def _queues_payload_locked(self, queues: dict[str, list[dict[str, Any]]],
                               presets: dict[str, QueuePreset]) -> dict[str, Any]:
        return {
            'queues': queues,
            'presets': [preset.to_dict() for preset in presets.values()],
            'daily_collection_seeded': True,
            'plan_runs': self._plan_runs,
            'manual_holds': self._manual_holds,
            'account_turns': self._account_turns,
            'completions': self._completions,
            'schedule_retry_counts': self._schedule_retry_counts,
            'progress_generation': self._progress_generation,
        }
