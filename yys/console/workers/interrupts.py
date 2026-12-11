"""Checkpoint and handle tasks that cut into the current run."""
from __future__ import annotations

from ... import game_maintenance
from ...persistence import device_state_root
from ...tasks import CUT_IN_CANDIDATES, CUT_IN_KEYS, INTERRUPT_PRIORITY, find_task, task_option_keys
from ..config_store import prepare_task_settings, record_task_parameters
from ..models import QueueItem, now_iso, queue_outcome
from ..pool import SkipTaskInterrupt
from ..safety import require_config_approval
from dataclasses import replace
from functools import partial
from maaplus import TaskStatus
from typing import Any, Callable
from .common import checkpoint_round, log_roster_audit, update_progress
from .. import worker as worker_bindings


class WorkerInterrupts:
    def interrupt(self, key: str, claim: Callable[[str], QueueItem | None], *, times: int | None = None,
                  options: dict[str, Any] | None = None) -> bool:
        """Keep the queue item pending until the running task yields a round boundary."""
        with self._interrupt_lock:
            with self._lock:
                device_id = self._device.id
                if self._manual_input_in_progress:
                    accepted = False
                    task_name, run_id = '', ''
                    message = '设备正在手动操作，插队任务保留在队列中'
                else:
                    current = self._current_item
                    config = self._active_config
                    confirmed = config[2].guards.confirmed_unverified_cut_ins if config else ()
                    allowed = key in CUT_IN_KEYS or key in CUT_IN_CANDIDATES and key in confirmed
                    if (current is None or not allowed or current.task == key or self._device.safe_mode
                            or self._stop_requested or self._skip_requested):
                        return False
                    retry = partial(self._submit_interrupt, key, claim, times=times, options=options)
                    self._waiting_interrupts.append((current.run_id, retry))
                    if current.task not in ('liudao', 'liudao_jue'):
                        return True
                    accepted = True
                    task_name, run_id = find_task(key).name, current.run_id
                    message = f'「{task_name}」已到点，将在「{current.task_name}」本轮结束后插队'
            self._log_store.append(device_id, logger_name='yys.console', task=task_name, kind='step',
                                   event='task.cut_in.waiting', run_id=run_id, message=message)
            return accepted

    def _submit_interrupt(self, key, claim, *, times, options):
        with self._interrupt_lock:
            with self._lock:
                tasks, current, config = self._injectable, self._current_item, self._active_config
                scheduler = self._active_app.scheduler if self._active_app is not None else None
                if (current is None or self._stop_requested or self._skip_requested or self._pause_requested
                        or config is None or scheduler is None or tasks is None or key not in tasks):
                    return False
                handle, handler = tasks[key]
                host_name, run_id = current.task_name, current.run_id
            # The same gates a queued run passes: risky switches of this task must be approved,
            # and the requested count must be something this handler can honour.
            previous_settings = getattr(handler, 'settings', None)
            task_settings = previous_settings
            try:
                effective = config[2]
                if task_option_keys(key):
                    effective, _ = prepare_task_settings(config[2], find_task(key), times, options=options)
                    task_settings = getattr(effective, key)
                require_config_approval(config[0], config[1], effective, key)
            except ValueError:
                return False
            if times is not None and hasattr(task_settings, 'times'):
                task_settings = replace(task_settings, times=times)
            elif times not in (None, 1):
                return False
            item = claim(run_id)
            if item is None:
                return False
            item.run_parameters = record_task_parameters(key, task_settings)
            if hasattr(handler, 'last_run'):
                handler.last_run = None
            if task_settings is not previous_settings:
                handler.settings = task_settings
            if key == 'guild':
                handler.automatic = bool(item.schedule_id)
            # Scheduler tasks are immutable and tracked by object: a copy with the cut-in priority
            # keeps the name (guards key on it) and the handler, and outranks the running task.
            task = handle.task
            if task.priority < INTERRUPT_PRIORITY:
                task = replace(task, priority=INTERRUPT_PRIORITY)
            if task is not handle.task:
                handle = type(handle)(handle.scheduler, task)
            entry = {'item': item, 'handle': handle, 'handler': handler, 'submitted': False}
            self._interrupt = entry
            self._interrupt_names.add(handle.task.name)
            if current.squad_id:
                self.squads.hold(current.squad_id, self._device.id, 'cut_in', enabled=True)
            with self._lock:
                current.status = 'paused'
        try:
            state_root = device_state_root(self._workspace_dir, self._device.identity or self._device.serial, current.account_id)
            log_roster_audit(self._log_store, self._device.id, item, effective, state_root)
            handle.submit()
            with self._interrupt_lock, self._lock:
                entry['submitted'] = True
                self._cut_in_item = item
                self._current_phase = self._current_preset_step = self._current_step = None
        except Exception as exc:  # the run ended in between: the item goes back to the queue
            self._log_store.append(self._device.id, level='WARNING', logger_name='yys.console',
                                   task=item.task_name, run_id=item.run_id,
                                   message=f'插队没有成功，改为排队执行: {exc}')
            self._settle_interrupt(final=True)
            return False
        self._log_store.append(
            self._device.id, logger_name='yys.console', task=item.task_name, kind='step', event='task.cut_in',
            run_id=item.run_id, message=f'「{item.task_name}」到点，在「{host_name}」轮次间隙插队，完成后回到「{host_name}」继续')
        self._notify_item(self._device.id, item)
        self._emit_state()
        return True

    def _rest(self, device_id: str, item: QueueItem, seconds: int, *, reason: str = '随机休息') -> None:
        """The random break between plan rounds; stop and skip end it at once."""
        self._log_store.append(device_id, logger_name='yys.console', kind='step', event='plan.rest',
                               task=item.group_name or item.task_name, run_id=item.run_id,
                               message=f'{reason} {seconds} 秒后继续')
        deadline = worker_bindings.time.monotonic() + seconds
        while worker_bindings.time.monotonic() < deadline:
            with self._lock:
                if self._stop_requested or self._skip_requested:
                    raise SkipTaskInterrupt()
            worker_bindings.time.sleep(min(0.2, max(0.0, deadline - worker_bindings.time.monotonic())))

    def _settle_interrupt(self, *, final: bool = False) -> None:
        """Record the cut-in task's outcome once it ends; at the end of the run, requeue it if it never ran."""
        with self._interrupt_lock:
            entry = self._interrupt
            if entry is None:
                return
            item, handle, handler = entry['item'], entry['handle'], entry['handler']
            status = handle.status if entry['submitted'] else None
            if status in (TaskStatus.DONE, TaskStatus.FAILED, TaskStatus.CANCELLED):
                failure = handle.failure
                if failure and isinstance(failure.error, game_maintenance.MaintenanceDetected):
                    self._cut_in_maintenance = failure.error
                    item.resume_checkpoint = checkpoint_round(item, handler)
                    item.status, item.error, item.finished_at = 'pending', '', ''
                    self._interrupt = None
                    with self._lock:
                        self._cut_in_item = None
                        app = self._active_app
                    self._notify_item(self._device.id, item)
                    if app:
                        app.stop()
                    return
                result = getattr(handler, 'result', None)
                update_progress(item, handler)
                if result is not None and hasattr(result, 'json'):
                    item.result = result.json()
                task_failed = getattr(getattr(result, 'status', None), 'name', '') == 'FAILED'
                with self._lock:
                    skipped = self._skip_requested or self._cut_in_skip_requested
                    stopped = self._stop_requested
                    self._cut_in_skip_requested = False
                if skipped:
                    item.status, item.error = 'skipped', 'skipped by user'
                elif stopped or status is TaskStatus.CANCELLED:
                    item.status, item.error = 'cancelled', 'stopped by user'
                elif failure is not None:
                    item.status, item.error = 'failed', str(failure.error)
                elif task_failed:
                    item.status, item.error = 'failed', getattr(result, 'reason', '') or 'task failed'
                else:
                    item.status = queue_outcome('done', item.result)
                if item.status == 'failed':
                    item.report_path = handle.scheduler.trace.reports.paths.get(handle.task.name, '')
                elif item.status == 'skipped':
                    item.report_path = handle.scheduler.trace.reports.skipped_paths.get(handle.task.name, '')
                item.finished_at = now_iso()
                self._interrupt = None
                manual_hold = item.manual_input_required
                with self._lock:
                    parent = self._current_item
                    self._cut_in_item = None
                    self._current_phase = self._current_preset_step = self._current_step = None
                    app = self._active_app if manual_hold else None
                    if manual_hold:
                        self._manual_hold_requested = True
                if parent and parent.squad_id:
                    if manual_hold:
                        self.squads.abort(parent.squad_id)
                    else:
                        self.squads.hold(parent.squad_id, self._device.id, 'cut_in', enabled=False)
                if manual_hold and app is not None:
                    try:
                        self._fleet.stop(self._device.id, wait=False)
                    except Exception:
                        app.stop()
                self._notify_item(self._device.id, item, finished=True)
            elif final:
                item.status, item.started_at, item.run_id = 'pending', '', ''
                item.completed, item.progress_target = 0, None
                item.confirmed_challenge = None
                item.run_parameters = None
                self._interrupt = None
                with self._lock:
                    parent = self._current_item
                    self._cut_in_item = None
                if parent and parent.squad_id:
                    self.squads.hold(parent.squad_id, self._device.id, 'cut_in', enabled=False)
                self._notify_item(self._device.id, item)

    def _retry_waiting_interrupt(self, run_id: str) -> None:
        with self._interrupt_lock:
            with self._lock:
                if self._pause_requested or self._stop_requested or self._skip_requested:
                    return
            while self._interrupt is None and self._injectable is not None and self._waiting_interrupts:
                owner, retry = self._waiting_interrupts.popleft()
                if owner != run_id:
                    continue
                try:
                    if retry():
                        return
                except OSError:
                    # Queue writes are rolled back. Retry from the next host tick
                    # without turning a persistence failure into a host failure.
                    if self._interrupt is None:
                        self._waiting_interrupts.appendleft((owner, retry))
                    return
