"""Record task completion, archive history, and deliver notifications."""
from __future__ import annotations

from ...notifications import PushError, TaskNotice
from ..completions import (
    can_retry_schedule_failure, completion_is_settled, completion_notice, countdown_due
)
from ..models import QueueItem, TERMINAL_QUEUE_STATUSES, now_iso
from copy import deepcopy
from dataclasses import replace
from functools import partial
from typing import Any
import sqlite3
from .common import _with_reason, logger


class CompletionService:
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

    def _archive_old_queue_items_locked(self, device_id: str) -> bool:
        from .. import service as service_bindings

        queue = self._queues[device_id]
        finished = [item for item in queue if item.status in TERMINAL_QUEUE_STATUSES]
        if len(finished) <= 20:
            return False
        old = sorted(finished, key=lambda item: item.finished_at or item.started_at)[:-20]
        device = self._devices.get(device_id)
        archived = set()
        for item in old:
            key = f'{item.id}-{item.attempt_id or "interrupted"}'
            try:
                service_bindings.append_queue_history(self.workspace_dir, {
                    **item.to_dict(), 'id': key, 'queue_item_id': item.id, 'device_id': device_id,
                    'device_name': device.name if device else device_id,
                })
            except (sqlite3.Error, OSError, ValueError):
                logger.warning('旧队列记录归档失败，将在下次任务结束时重试', exc_info=True)
                break
            archived.add(item.id)
        if archived:
            self._queues[device_id] = [item for item in queue if item.id not in archived]
        return bool(archived)

    def _handle_item_finished(self, device_id: str, item: QueueItem) -> None:
        waiting_to_start = item.status == 'pending' and item.manual_input_required and bool(item.run_id)
        with self._lock:
            previous_items = list(self._queues.get(device_id, ()))
            previous_run = deepcopy(self._plan_runs.get(item.group_id))
            replacement = self._replace_item_locked(device_id, item)
            if replacement is None:
                return
            index, previous_item = replacement
            if (item.drained_for or item.runtime_hold_until) and item.status == 'pending' and previous_item.status in ('running', 'paused'):
                queue = self._queues[device_id]
                queue.append(queue.pop(index))
                try:
                    snapshot = self._save_queues_locked()[device_id]
                except BaseException:
                    self._queues[device_id] = previous_items
                    raise
                self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
                if item.runtime_hold_until:
                    self._notify_runtime_limit(device_id, item)
                    if item.squad_id:
                        self.pool.squads.abort(item.squad_id)
                return
            if item.status == 'maintenance_wait' or (item.status == 'pending' and not waiting_to_start and (
                    previous_item.status == 'maintenance_wait' or (item.resume_checkpoint or {}).get('frozen_restarts')
                    or (item.resume_checkpoint or {}).get('soul_capacity_boundary'))):
                queue = self._queues[device_id]
                queue.insert(0, queue.pop(index))
                try:
                    snapshot = self._save_queues_locked()[device_id]
                except BaseException:
                    self._queues[device_id] = previous_items
                    raise
                self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
                self.broadcaster.publish({'type': 'devices_updated'})
                if item.status == 'maintenance_wait' and previous_item.status != item.status:
                    if item.squad_id:
                        self.pool.squads.abort(item.squad_id)
                    notice = item.game_maintenance
                    reason = f"检测到{notice['reason']}，预计 {notice['expected_at'][11:16]} 自动重连续跑"
                    self.log_store.append(device_id, level='INFO', logger_name='yys.console', task=item.task_name,
                                          event='maintenance.wait', message=reason)
                    device = self._devices.get(device_id)
                    self.notifications.publish(TaskNotice(item.task_name, 'maintenance_wait', self._clock().isoformat(),
                        reason=reason, task_key=item.task, device_id=device_id, device_name=device.name if device else ''),
                        lambda error: self._report_push_error({'device_id': device_id, 'task_name': item.task_name}, error))
                return
            if (collector := self.metrics_collector) is not None and item.status in TERMINAL_QUEUE_STATUSES:
                collector.task_finished(item, device_id=device_id)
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
                    if (previous_item.status != 'maintenance_wait' and not item.resume_checkpoint and not item.completed
                            and item.budget_battle_limit is None and item.budget_stamina_limit is None):
                        self._reset_queue_attempt(self._queues[device_id][index])
                else:
                    key = self._record_completion_locked(device_id, item)
                    completion = self._completions[key]
                    if failed_at := completion.pop('retry_failed_at', ''):
                        retry_note = self._prepare_schedule_retry_locked(completion, failed_at)
                    self._handle_resource_policy_locked(device_id, item)
                    plan = self._plan_runs.get(item.group_id)
                    plan_note = self._advance_plan_locked(device_id, item)
                    loop_outcome = self._rotate_loop_locked(device_id, item, plan)
                    self._archive_old_queue_items_locked(device_id)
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
            if item.squad_id:
                if item.squad_recovery:
                    if item.status != 'done' or not (item.result or {}).get('details', {}).get(
                            'refilled' if item.task == 'stamina_box' else 'cleared'):
                        self.pool.squads.abort(item.squad_id)
                elif any(q.squad_id == item.squad_id and q.squad_recovery and q.status == 'pending'
                         for q in self._queues[device_id]):
                    self.pool.squads.hold(item.squad_id, device_id, 'resources', enabled=True)
                else:
                    successful = item.status == 'done' and item.completed >= (item.times or 1)
                    self.pool.squads.finish(item.squad_id, device_id, successful=successful)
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
        plan_personal = item.task == 'personal' and bool(item.group_id)
        if notify and device and not device.safe_mode and not plan_personal and countdown_due(entry) is not None:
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
        from .. import service as service_bindings

        if completion['history_pending']:
            entry = completion['entry']
            try:
                service_bindings.append_queue_history(self.workspace_dir, entry)
            except (sqlite3.Error, OSError, ValueError):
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
            if completion is None or completion['sending']:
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
            if completion is None or status == 'pending':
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
                if old.status == 'maintenance_wait' and (old.game_maintenance or {}).get('auto_resume') is False:
                    # A probe may finish after the operator stopped this device.
                    return None
                queue[index] = QueueItem.from_dict(item.to_dict())
                queue[index].rounds = old.rounds  # "finish this round" can change while a worker is active
                return index, old
        return None
