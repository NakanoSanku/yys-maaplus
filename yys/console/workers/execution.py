"""Freeze task settings, track progress and run one item."""
from __future__ import annotations

from .. import arbitration, plans, squad
from ... import game_maintenance
from ...bootstrap import QueueConnectionCache, QueueResourceCache, device_lease
from ...game_login import LoginVerificationRequired
from ...guards import ResourceExhausted
from ...handlers.battle import BattleHandler, Phase
from ...humanization import boundary_pause
from ...narration import friendly_error
from ...persistence import Journal, initialize_device_state, journal_scope
from ...steps import requested_round_boundary
from ...tasks import find_task
from ...telemetry import ROI_TASKS, RunBalance, track_run_balance
from ...viewport import VIEWPORT_BLACK, ViewportRecoveryRequired
from ..config_store import prepare_task_settings, record_task_parameters, validate_toml_text
from ..logs import ConsoleTraceSession, bind_device_thread, log_context, unbind_device_threads
from ..models import DeviceConfig, QueueItem, now_dt, now_iso, queue_outcome
from ..paths import config_path as resolve_config_path, validate_adb_path
from ..pool import SkipTaskInterrupt
from ..safety import require_config_approval
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from hashlib import sha256
from maaplus import TaskFailedError
from pathlib import Path
from typing import Any
from .common import ConsoleScheduler, checkpoint_round, log_roster_audit, update_progress
from .soul_capacity import QueueCapacityWatch
from .. import worker as worker_bindings


class WorkerExecution:
    def _instrument_app(self, app: Any, item: QueueItem, *, trace: ConsoleTraceSession, state_root: Path,
                        balance: RunBalance | None = None, capacity: QueueCapacityWatch | None = None) -> Any:
        self._raw_screenshot_fn = app.scheduler.runtime.screenshot

        def started_control() -> None:
            bind_device_thread(self._device.id, task_name=item.task_name, store=self._log_store, run_id=item.run_id)
            with self._lock:
                stop = self._stop_requested or self._skip_requested
                pause = self._pause_requested
                self._state = 'stopping' if stop else 'paused' if pause else 'running'
                if pause and not stop:
                    item.status = 'paused'
            if stop:
                app.stop()
            elif pause:
                self._fleet.pause(self._device.id)

        def started() -> None:
            with self._control_lock:
                started_control()
            self._notify_item(self._device.id, item, progress_in_state=True)
            self._emit_state()

        @contextmanager
        def tick_scope(task_name):
            bind_device_thread(self._device.id, task_name=task_name, store=self._log_store, run_id=item.run_id)
            # A pause arriving after scheduler selection must still prevent the next tick.
            with self._condition:
                while self._pause_requested and not (self._stop_requested or self._skip_requested):
                    self._condition.wait(timeout=0.05)
            with self._tick_lock, journal_scope(state_root), game_maintenance.supervising(self._clock):
                self._settle_interrupt()
                with self._interrupt_lock:
                    entry = self._interrupt
                    if entry is not None and entry['item'].task_name == task_name:
                        active, reader = entry['item'], entry['handler']
                    else:
                        active, reader = item, self._progress_reader
                with self._lock:
                    allowed = not (self._stop_requested or self._skip_requested or self._manual_hold_requested
                                   or self._cut_in_maintenance)
                    self._in_tick = allowed
                    resumed = allowed and active is item and item.status == 'paused' and not self._pause_requested
                    if resumed:
                        item.status = 'running'
                if resumed:
                    self._notify_item(self._device.id, item)
                    self._emit_state()
                try:
                    group_id = item.squad_id if active is item and task_name == item.task_name else ''
                    wallet = balance if active is item and task_name == item.task_name else None
                    if balance is not None and active is not item:
                        balance.mixed = True
                    request = requested_round_boundary.set(
                        lambda key: bool(active is item and key == item.task and (
                            self._drain_target and not item.squad_id and (item.priority or arbitration.tier(item.task)) >= 4
                            or self.runtime_limits and self.runtime_limits.blocked_until(self._device, item.account_id)
                            or capacity and capacity.request_boundary(key))))
                    with squad.scope(getattr(self, 'squads', None), group_id, self._device.id), track_run_balance(wallet):
                        yield allowed
                finally:
                    requested_round_boundary.reset(request)
                    preset_step = trace.preset_step(task_name)
                    step = trace.latest_step(task_name) if active.task in ('liudao', 'liudao_jue') else None
                    with self._lock:
                        self._in_tick = False
                        changed = update_progress(active, reader)
                        phase = getattr(reader, 'current_phase', None)
                        phase_changed = phase != self._current_phase
                        self._current_phase = phase
                        preset_step_changed = preset_step != self._current_preset_step
                        self._current_preset_step = preset_step
                        step_changed = step != self._current_step
                        self._current_step = step
                        paused = self._pause_requested and not self._stop_requested
                        if paused:
                            self._state = 'paused'
                            active.status = 'paused'
                    if capacity is not None and active is item and task_name == item.task_name and changed:
                        capacity.credit(item.completed)
                    if paused and self.runtime_limits:
                        self.runtime_limits.stop(self._device.id)
                    if changed or paused:
                        self._notify_item(self._device.id, active, progress_in_state=changed and not paused)
                    if changed or paused or phase_changed or preset_step_changed or step_changed:
                        self._emit_state()

        def on_boundary(task_name):
            if task_name == item.task_name:
                if self.runtime_limits:
                    self._runtime_hold_until = self.runtime_limits.blocked_until(self._device, item.account_id)
                with self._lock:
                    if (self._drain_target and not item.squad_id and not self._cut_in_item
                            and (item.priority or arbitration.tier(item.task)) >= 4):
                        self._drained_for = self._drain_target
                if self._drained_for or self._runtime_hold_until:
                    app.stop()
                    return
                if capacity is not None and capacity.pause_at_boundary():
                    app.stop()
                    return
                self._retry_waiting_interrupt(item.run_id)

        def on_frame(image):
            captured_at = now_dt()
            with self._lock:
                if self._active_app is app:
                    # MaaFW supplies an owned snapshot for each capture.
                    self._task_frame = (image, captured_at)

        app.scheduler = ConsoleScheduler.wrap(
            app.scheduler, tick_scope=tick_scope, on_started=started, on_frame=on_frame, on_boundary=on_boundary,
        )
        return app

    def _complete_item(self, item: QueueItem) -> None:
        with self._lock:
            if not self._apply_stop_outcome_locked(item):
                item.status = queue_outcome('done', item.result)
                if item.status == 'done':
                    self._last_error = ''

    def _execute_item(
        self, device: DeviceConfig, item: QueueItem, leases: ExitStack, resources: QueueResourceCache,
        connections: QueueConnectionCache,
    ) -> None:
        if ((item.result or {}).get('details') or {}).get('policy_skip'):
            item.status, item.finished_at = 'skipped', now_iso()
            self._notify_item(device.id, item, finished=True)
            return
        with self._lock:
            item.status = 'running'
            item.started_at = item.started_at or now_iso()
            item.error = ''
            if item.manual_input_required:
                item.result = None
                item.report_path = ''
            self._current_item = item
            self._drained_for = ''
            self._runtime_hold_until = 0
            self._cut_in_maintenance = None
            self._current_phase = None
            self._current_preset_step = None
            self._current_step = None
        self._notify_item(device.id, item)

        task_name = item.task_name or item.task
        runs_root = self._workspace_dir / '.maaplus/runs'
        trace = ConsoleTraceSession(runs_root, device_id=device.id, log_store=self._log_store, task_name=task_name,
                                    run_id=item.run_id or None)
        with self._lock:
            item.run_id = trace.run_id
        registered_fleet = False
        handler = None
        app: Any = None
        plugin = None
        balance = RunBalance() if item.task in ROI_TASKS else None
        elapsed_at = None
        frozen_checkpoint = None
        capacity_check_active = False
        paused_for_capacity = False

        with log_context(device_id=device.id, task_name=task_name, store=self._log_store, run_id=trace.run_id):
            try:
                spec = find_task(item.task)
                task_name = spec.name
                trace.write('task.started', task=task_name)
                with self._lock:
                    if self._stop_requested or self._skip_requested:
                        raise SkipTaskInterrupt()
                if item.squad_id and self.squads.state(item.squad_id, device.id)[0] in ('aborted', 'finished'):
                    raise SkipTaskInterrupt()
                account = device.accounts.get(item.account_id)
                if item.account_id and account is None:
                    raise ValueError('此队列项的账号资料已移除')
                if device.accounts and not account:
                    raise ValueError('多账号设备的队列项未绑定账号，需重新选择')
                config_path = resolve_config_path(account.config_file if account else device.config_file, self._workspace_dir)
                raw_toml = config_path.read_text(encoding='utf-8-sig')
                if item.squad_id and not self.squads.accepts_config(item.squad_id, device.id, sha256(raw_toml.encode()).hexdigest()):
                    raise ValueError('协作组队配置已修改，请重新核对并发起组队')
                settings = validate_toml_text(raw_toml, config_path)
                validate_adb_path(settings.device.adb_path, self._workspace_dir)
                explicit_keys = settings.explicit_keys
                if device.serial and settings.device.serial != device.serial and not device.safe_mode:
                    settings = replace(settings, device=replace(settings.device, serial=device.serial))
                if device.adb_path and settings.device.adb_path != device.adb_path:
                    settings = replace(settings, device=replace(settings.device, adb_path=device.adb_path))
                if settings.explicit_keys != explicit_keys:
                    object.__setattr__(settings, 'explicit_keys', explicit_keys)

                if (rest_seconds := int(item.options.get('rest_s') or 0)) > 0:
                    self._rest(device.id, item, rest_seconds)
                elif not item.resume_checkpoint and (pause := boundary_pause(settings)):
                    self._rest(device.id, item, pause, reason='长时间挂机后自然停顿')
                checkpoint = item.resume_checkpoint or {}
                total_target = checkpoint.get('target', item.progress_target or item.times)
                remaining = item.times
                if checkpoint and total_target is not None:
                    remaining = total_target - checkpoint.get('completed', 0)
                    if item.budget_battle_limit is not None and spec.key not in ('exploration', 'event_tower'):
                        remaining = min(remaining, item.budget_battle_limit - checkpoint.get('battles', 0))
                    if remaining <= 0:
                        complete = item.completed >= total_target
                        item.status = 'done' if complete else 'skipped'
                        item.result = {'status': 'completed' if complete else 'skipped',
                                       'reason': '已确认全部轮次' if complete else '已达预留预算，保留已确认场次',
                                       'details': {'completed': item.completed, 'target': total_target,
                                                   'stamina_battles': checkpoint.get('battles', 0)}}
                        return
                effective_settings, overrides = prepare_task_settings(
                    settings, spec, remaining, device_serial=device.serial, safe_mode=device.safe_mode,
                    options=item.options,
                )
                if checkpoint and spec.key == 'event_tower':
                    cfg = effective_settings.event_tower
                    effective_settings = replace(effective_settings, event_tower=replace(cfg,
                        ticket_budget=max(0, cfg.ticket_budget - checkpoint.get('tickets', 0)),
                        stamina_budget=max(0, cfg.stamina_budget - checkpoint['battles']),
                        boss_budget=max(0, cfg.boss_budget - checkpoint.get('bosses', 0))))
                if checkpoint and spec.key == 'delegation':
                    cfg = effective_settings.delegation
                    remaining_dispatches = cfg.max_missions - checkpoint.get('dispatches', 0)
                    effective_settings = replace(effective_settings, delegation=replace(cfg,
                        dispatch_missions=cfg.dispatch_missions and remaining_dispatches > 0,
                        max_missions=max(1, remaining_dispatches)))
                if account:
                    effective_settings = replace(effective_settings, account_switch=replace(effective_settings.account_switch,
                        login_id=account.login_id, channel=account.channel, role=account.role, server=account.server))
                if item.on_no_stamina:
                    effective_settings = replace(effective_settings, guards=replace(effective_settings.guards,
                                                 on_no_stamina=item.on_no_stamina))
                if account and spec.key == 'account_switch':
                    # This exact login binding was already confirmed by the local device administrator.
                    require_config_approval(config_path, raw_toml, effective_settings, spec.key,
                                            approved_fields=('account_switch.login_id',))
                else:
                    require_config_approval(config_path, raw_toml, effective_settings, spec.key)
                verify_saved_login = bool(checkpoint and not account and effective_settings.account_switch.role)
                if verify_saved_login:
                    require_config_approval(config_path, raw_toml, effective_settings, 'account_switch')
                if spec.key in ('monthly', 'event_tower') and effective_settings.plugins.event_id:
                    from ...plugins import EventStore
                    plugin = EventStore(self._workspace_dir).selected(effective_settings)
                config = getattr(effective_settings, spec.key)
                run_count = (overrides or {}).get(spec.key, {}).get('times')
                with self._lock:
                    item.run_parameters = record_task_parameters(spec.key, config, run_count)
                debug_images = 'hits' if device.safe_mode else 'on_failure'
                app = self._build_device_app(device, effective_settings, debug_images=debug_images, trace=trace,
                                             resources=resources, connections=connections, squad_start=bool(item.squad_id))
                if device.identity == device.serial:
                    connected_identity = self._identity_resolver(device)
                    if connected_identity != device.identity:
                        leases.enter_context(device_lease(connected_identity))
                        device.identity = connected_identity
                device_root = initialize_device_state(self._workspace_dir, device.identity)
                state_root = initialize_device_state(self._workspace_dir, device.identity, account.id) if account else device_root
                if account:
                    from ...accounts import verify_account_binding
                    verify_account_binding(state_root, account)
                if account or verify_saved_login:
                    app.scheduler.runtime.account_verification_pending = True
                capacity = QueueCapacityWatch.build(spec.key, config, effective_settings.guards, root=state_root,
                    completed=checkpoint.get('completed', 0), safe_mode=device.safe_mode, grouped=bool(item.squad_id),
                    clock=self._clock, times=run_count)
                if capacity and checkpoint.get('soul_capacity_boundary'):
                    capacity.can_drain = False
                task_app = self._instrument_app(app, item, trace=trace, state_root=state_root, balance=balance,
                                                capacity=capacity)
                with self._lock:
                    self._active_app = app
                    self._active_config = (config_path, raw_toml, settings)
                with journal_scope(state_root):
                    log_roster_audit(self._log_store, device.id, item, effective_settings, state_root)
                    tasks = worker_bindings.register_tasks(task_app, effective_settings, overrides=overrides,
                                           **({'plugin_host': plugin} if plugin else {}))
                if device.safe_mode:
                    worker_bindings.install_live_observer(app, spec)
                identity = device.identity or device.serial or device.id
                self._fleet.register(device.id, identity, app)
                registered_fleet = True

                def run_managed(interval: int = 0, raise_on_failure: bool = True) -> None:
                    # Start and control requests share this lock. Scheduler initialization
                    # resets pause/stop flags, so the on_started safe point reapplies them.
                    with self._lock:
                        if self._stop_requested or self._skip_requested:
                            raise SkipTaskInterrupt()
                        self._state = 'pausing' if self._pause_requested else 'starting'
                        if self.runtime_limits and not self._pause_requested:
                            self.runtime_limits.start(device, item.account_id)
                        self._fleet.start(device.id, interval=interval)
                    self._emit_state()
                    self._fleet.wait(device.id)
                    with self._lock:
                        if self._skip_requested or self._stop_requested or self._manual_hold_requested:
                            raise SkipTaskInterrupt()
                    if raise_on_failure:
                        app.raise_for_failures()

                def verified_account(handler):
                    result = getattr(handler, 'result', None)
                    if not result or result.details.get('account_verified') is not True:
                        raise RuntimeError('未取得账号身份核对回执')
                    if account:
                        verify_account_binding(state_root, account, record=True)
                        Journal('active_account', device_root).write({'id': account.id})
                    app.scheduler.runtime.account_verification_pending = False

                if (account or verify_saved_login) and spec.key != 'account_switch':
                    switch, check = tasks['account_switch']
                    switch.submit()
                    run_managed(interval=effective_settings.device.interval_ms)
                    verified_account(check)
                if capacity is not None:
                    forecast = capacity.forecast()
                    if forecast and forecast['warning']:
                        capacity.warn(forecast['projected'])
                        self._log_store.append(device.id, level='WARNING', logger_name=__name__, task=task_name,
                            event='soul_capacity.warning', run_id=trace.run_id, fields=forecast,
                            message=f"御魂即将爆仓，下一批预计 {forecast['projected']}/{forecast['maximum']}")
                    if capacity.allowed and (forecast is None or forecast['warning']):
                        require_config_approval(config_path, raw_toml, effective_settings, 'soul_cleanup')
                        setup, cleanup = tasks['soul_cleanup']
                        cleanup.preemptive = (capacity.threshold, capacity.rounds, spec.key)
                        setup.submit()
                        capacity_check_active = True
                        run_managed(interval=effective_settings.device.interval_ms)
                        capacity_check_active = False
                        outcome = cleanup.result
                        details = getattr(outcome, 'details', {})
                        if details.get('capacity_checked') is not True:
                            reason = getattr(outcome, 'reason', '未确认预防性御魂整理结果')
                            paused_for_capacity = True
                            item.status = 'pending'
                            item.result = {'status': 'skipped', 'reason': reason,
                                           'details': {'manual_input_required': True}}
                            return
                        if details.get('cleared') is True:
                            capacity.can_drain = False
                            trace.write('logic.step', task=task_name, message='已核对御魂腾出的库容，继续原任务')
                if item.squad_id and not item.squad_recovery:
                    self.squads.hold(item.squad_id, device.id, 'resources', enabled=False)
                    while True:
                        squad_state, _, _ = self.squads.state(item.squad_id, device.id, arrive=True)
                        if squad_state == 'ready':
                            break
                        with self._condition:
                            if self._stop_requested or self._skip_requested or squad_state in ('aborted', 'finished'):
                                raise RuntimeError('组队成员未能就位，小队已安全结束')
                            self._condition.wait(timeout=0.2)
                handle, handler = tasks[spec.key]
                if hasattr(handler, 'budget_battle_limit'):
                    handler.budget_battle_limit = (max(0, item.budget_battle_limit - checkpoint.get('battles',0))
                                                   if item.budget_battle_limit is not None else None)
                if hasattr(handler, 'budget_stamina_limit'):
                    handler.budget_stamina_limit = (max(0, item.budget_stamina_limit - checkpoint.get('points', 0)
                                                       - checkpoint.get('uncertain_points', 0))
                                                    if item.budget_stamina_limit is not None else None)
                if spec.key == 'guild':
                    handler.automatic = bool(item.schedule_id and not item.group_id)
                self._progress_reader = handler
                handle.submit()
                elapsed_at = worker_bindings.time.monotonic() if balance is not None else None
                with self._interrupt_lock:
                    self._interrupt_names = set()
                    self._injectable = tasks
                run_managed(interval=effective_settings.device.interval_ms, raise_on_failure=False)
                with self._interrupt_lock:
                    self._injectable = None
                    self._settle_interrupt(final=True)
                    cut_in = set(self._interrupt_names)
                if self._cut_in_maintenance:
                    raise self._cut_in_maintenance
                # A cut-in task that failed is reported on its own queue item, not on this one.
                own_failures = tuple(f for f in app.failures if f.task_name not in cut_in)
                if own_failures:
                    raise TaskFailedError(own_failures)
                if capacity is not None and capacity.pause:
                    item.resume_checkpoint = {**checkpoint_round(item, handler), 'soul_capacity_boundary': 1}
                    item.status, item.result = 'pending', None
                    paused_for_capacity = True
                    return
                if self._drained_for or self._runtime_hold_until:
                    from ...steps import close_active_buffs
                    close_active_buffs(app.scheduler.runtime, timeout=1500)
                    item.resume_checkpoint = checkpoint_round(item, handler)
                    item.status, item.drained_for = 'pending', self._drained_for
                    item.runtime_hold_until = self._runtime_hold_until
                    item.result = None
                    trace.write('logic.step', task=task_name, message=('已达每日运行上限，保留剩余场次'
                                if self._runtime_hold_until else '回合已结算，保留剩余场次，为限时任务让出设备'))
                    return
                if account and spec.key == 'account_switch':
                    verified_account(handler)
                with self._lock:
                    update_progress(item, handler)
                result_obj = getattr(handler, 'result', None)
                reason = getattr(getattr(handler, 'last_run', None), 'reason', '')
                if result_obj is None and reason:
                    with self._lock:
                        item.result = {'reason': str(reason)}   # e.g. 寮突 already beaten today
                if result_obj is not None and hasattr(result_obj, 'json'):
                    with self._lock:
                        item.result = result_obj.json()
                    from ...handlers.common import Status

                    if getattr(result_obj, 'status', None) is Status.FAILED:
                        raise RuntimeError(getattr(result_obj, 'reason', '') or 'task failed')

                if (checkpoint and item.budget_battle_limit is not None and remaining is not None and total_target is not None
                        and item.completed == checkpoint.get('completed', 0) + remaining < total_target
                        and spec.key not in ('exploration', 'event_tower')):
                    item.result = {**(item.result or {}), 'status': 'skipped', 'reason': '已达预留预算，保留已确认场次'}

                self._complete_item(item)
            except SkipTaskInterrupt:
                with self._lock:
                    if self._skip_requested:
                        item.status, item.error = 'skipped', 'skipped by user'
                    elif self._manual_hold_requested:
                        item.status, item.error = 'cancelled', '插队任务需要手动处理，已暂停队列'
                    else:
                        item.status, item.error = 'cancelled', 'stopped by user'
            except Exception as exc:
                connections.clear()
                with self._lock:
                    if not self._apply_stop_outcome_locked(item):
                        recovery_errors = (game_maintenance.MaintenanceDetected, LoginVerificationRequired,
                                           ViewportRecoveryRequired, ResourceExhausted)
                        cause = exc
                        if (isinstance(exc, TaskFailedError) and len(exc.failures) == 1
                                and (exc.failures[0].task_name == task_name or
                                     isinstance(exc.failures[0].error, recovery_errors))):
                            cause = exc.failures[0].error
                        if isinstance(cause, game_maintenance.MaintenanceDetected):
                            item.resume_checkpoint = checkpoint_round(item, handler)
                            item.game_maintenance = dict(cause.record)
                            self._game_wait = item.game_maintenance
                            item.status, item.error = 'maintenance_wait', ''
                        else:
                            item.status = 'failed'
                        if isinstance(cause, ViewportRecoveryRequired):
                            item.result = {'status': 'failed', 'reason': str(cause),
                                           'details': {'manual_input_required': True, 'classification': VIEWPORT_BLACK}}
                        if isinstance(cause, LoginVerificationRequired):
                            item.result = cause.outcome(effective_settings.guards)
                        if isinstance(cause, ResourceExhausted):
                            item.result = {'status': 'failed', 'reason': str(cause),
                                           'details': {'resource_stop': cause.resource, 'resource_policy': cause.policy}}
                        if capacity_check_active and not isinstance(cause, recovery_errors):
                            paused_for_capacity = True
                            item.status = 'pending'
                            item.result = {'status': 'skipped', 'reason': '预防性御魂整理未完成，请在游戏内核对',
                                           'details': {'manual_input_required': True}}
                        if item.status != 'maintenance_wait':
                            item.error = friendly_error(str(cause) or type(cause).__name__)
                            self._last_error = item.error
                if item.status == 'maintenance_wait' and app is not None:
                    from ...steps import close_active_buffs
                    try:
                        close_active_buffs(app.scheduler.runtime, timeout=1500)
                    except (RuntimeError, TimeoutError, OSError):
                        pass
                if item.status == 'failed':
                    report = trace.reports.for_exception(trace, task_name, cause if isinstance(cause, LoginVerificationRequired) else exc)
                    with self._lock:
                        item.report_path = report
                    if (isinstance(cause, TimeoutError) and self.emulator_power and not device.safe_mode
                            and not item.squad_id and not self._interrupt_names
                            and isinstance(handler, BattleHandler)
                            and not (item.resume_checkpoint or {}).get('frozen_restarts')):
                        run = handler.last_run
                        # A challenge input or unconfirmed settlement must never be replayed.
                        if run is None or run.phase in (Phase.CONFIGURE, Phase.PRESET, Phase.LOCK, Phase.BUFF):
                            trace.profiler.stall()
                            if trace.profiler.confirmed_frozen():
                                frozen_checkpoint = checkpoint_round(item, handler)
            finally:
                with self._lock:
                    item.finished_at = ''
                    if item.status not in ('maintenance_wait', 'pending'):
                        item.finished_at = now_iso()
                        run = getattr(handler, 'last_run', None)
                        prior = item.resume_checkpoint or {}
                        if item.task in plans.POINT_COST_TASKS and run is not None and item.budget_stamina_limit is not None:
                            item.result = dict(item.result or {})
                            item.result['details'] = {**(item.result.get('details') or {}),
                                'stamina_spent': run.cost + prior.get('points', 0),
                                'stamina_unconfirmed': run.unconfirmed_cost + prior.get('uncertain_points', 0)}
                        if ((item.result or {}).get('details') or {}).get('resource_stop') == 'stamina':
                            update_progress(item, handler)
                            if item.budget_battle_limit is not None and run is not None:
                                used = getattr(run, 'stamina_battles', None)
                                if item.task == 'exploration':
                                    used = max(run.attacks, run.victories + run.defeats)
                                if isinstance(used, int):
                                    item.result['details']['stamina_battles'] = used
                        if run is not None and hasattr(run, 'defeats'):
                            wins = getattr(run, 'victories', getattr(run, 'completed', 0))
                            if wins or run.defeats or prior:
                                item.result = dict(item.result or {})
                                details = item.result.get('details') or {}
                                item.result['details'] = {**details, 'wins': wins + prior.get('completed', 0),
                                                          'defeats': run.defeats + prior.get('defeats', 0)}
                        if prior and item.result is not None:
                            details = item.result.setdefault('details', {})
                            details.update(completed=item.completed, target=item.progress_target)
                            if 'stamina_battles' in details and run is not None:
                                details['stamina_battles'] += prior.get('battles', 0)
                            elif run is not None and item.budget_battle_limit is not None:
                                details['stamina_battles'] = (prior.get('battles', 0) + item.completed - prior.get('completed', 0)
                                                             + getattr(run, 'defeats', 0))
                        if balance is not None and elapsed_at is not None and not prior:
                            item.result = dict(item.result or {})
                            details = item.result.setdefault('details', {})
                            details['runtime_seconds'] = max(0, worker_bindings.time.monotonic() - elapsed_at)
                            if deltas := balance.deltas():
                                details['wallet_delta'] = deltas
                try:
                    reason = (item.result or {}).get('reason', '')
                    if item.status == 'pending' and (paused_for_capacity or item.manual_input_required):
                        message = f'{reason}。任务保留在队列。' if reason else '当前回合已结算，先核对御魂库容'
                        trace.write('logic.step', task=task_name, message=message, soul_capacity_paused=paused_for_capacity)
                    else:
                        if item.status in ('skipped', 'cancelled') and item.error:
                            reason = item.error
                        trace.write(f'task.{item.status}', task=task_name, completed=item.completed,
                                    target=item.progress_target, status=item.status, error=item.error,
                                    report_path=item.report_path, reason=reason)
                        if plugin:
                            if item.status == 'failed' and item.report_path:
                                plugin.on_failure_report(trace)
                            plugin.on_task_finished(trace, item.status)
                        if item.status == 'skipped':
                            with self._lock:
                                item.report_path = trace.reports.skipped_paths.get(task_name, '')
                except Exception:
                    pass
                with self._interrupt_lock:
                    self._injectable = None
                    self._active_config = None
                    self._waiting_interrupts.clear()
                    self._settle_interrupt(final=True)
                with self._tick_lock:
                    with self._lock:
                        self._clear_active_task_locked()
                    if registered_fleet:
                        try:
                            self._fleet.remove(device.id, wait=True)
                        except Exception:
                            connections.clear()
                    if app is not None and not registered_fleet:
                        try:
                            app.close()
                        except Exception:
                            connections.clear()
                if self.runtime_limits:
                    self.runtime_limits.stop(device.id)
                if frozen_checkpoint is not None:
                    self._resume_after_freeze(device, item, frozen_checkpoint, trace)
                try:
                    trace.close()
                except Exception:
                    pass
                unbind_device_threads(device.id)
                self._notify_item(device.id, item, finished=True)
