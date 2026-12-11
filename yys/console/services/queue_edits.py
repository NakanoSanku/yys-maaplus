"""Transactional queue mutations and repeat or retry operations."""
from __future__ import annotations

from ...tasks import (
    REMAINING_QUEUE_KEYS, find_task, task_option_keys, validate_task_options, validate_task_times
)
from ..models import QUEUE_STATUSES, QueueItem, QueuePreset, TERMINAL_QUEUE_STATUSES
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from typing import Any
from uuid import NAMESPACE_URL, uuid5
from .common import QueueEditConflict, _QueueEdit


class QueueEdits:
    @staticmethod
    def _reset_queue_attempt(target: QueueItem) -> None:
        spec = find_task(target.task)
        target.task, target.task_name = spec.key, spec.name
        target.status = 'pending'
        target.attempt_id = ''
        target.run_id = ''
        target.completed = 0
        target.progress_target = None
        target.resume_checkpoint = target.game_maintenance = None
        target.drained_for = ''
        target.runtime_hold_until = 0
        target.budget_battle_limit = None
        target.budget_stamina_limit = None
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
        target.deadline_at = ''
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

    def update_queue_item(self, device_id: str, item_id: str, patch: dict[str, Any], *, operator: bool = False) -> list[dict[str, Any]]:
        """Edit an unclaimed item and its future loop slot, without changing global settings."""
        self._ensure_device(device_id)
        fields = set(patch) - {'expected_status'}
        if not fields or fields - {'task', 'times', 'options', 'account_id'}:
            raise ValueError('仅支持修改任务类型、执行次数、账号和任务选项')
        expected_status = patch.get('expected_status')
        if 'expected_status' in patch and expected_status not in QUEUE_STATUSES:
            raise ValueError('无效的任务状态')
        with self._lock:
            target = self._queue_item_locked(device_id, item_id)
            if expected_status is not None and target.status != expected_status:
                raise QueueEditConflict('任务状态已变化，请关闭窗口后重新打开任务。')
            if target.status in ('running', 'paused', 'maintenance_wait') or (
                    target.status == 'pending' and target.resume_checkpoint is not None):
                raise ValueError('运行中或已暂停的任务请先停止再修改')
            spec = find_task(patch.get('task', target.task))
            times = patch.get('times', target.times)
            validate_task_times(spec.key, times)
            options = validate_task_options(spec.key, patch.get('options'))
            account = self._account_for(device_id, patch['account_id']) if 'account_id' in patch else target.account_id
            effective_options = options if 'options' in patch or spec.key != target.task else target.options
            if operator and effective_options:
                self._check_operator_entries(device_id, [dict(task=spec.key, times=times, options=effective_options,
                                                             account_id=account)])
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
                changed_task = spec.key != target.task
                target.task, target.task_name, target.times, target.account_id = spec.key, spec.name, times, account
                run = self._plan_runs.get(target.group_id)
                if run and 0 <= target.plan_index < len(run['items']):
                    entry = run['items'][target.plan_index]
                    if changed_task:
                        entry.pop('stamina_cost', None)
                    entry.update(task=spec.key, times=times,
                                 options={k: v for k, v in target.options.items() if k != 'rest_s'})
                    if account:
                        entry['account_id'] = account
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
                entries = [{'task': q.task, 'times': q.times, 'account_id': q.account_id,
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
                from ..history_index import queue_attempt
                entry = queue_attempt(self.workspace_dir, device_id, item_id, result_id)
                if entry is None:
                    raise KeyError('原任务记录不存在')
                source = QueueItem.from_dict({**entry, 'id': item_id})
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
            item.account_id = source.account_id
            item.id = pending_id
            added, = self._commit_items(device_id, [item], {}, occurrence_id='', front=False)
            return added
