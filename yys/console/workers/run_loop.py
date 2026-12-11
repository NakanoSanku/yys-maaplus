"""Hardware lease, game maintenance probing, and app construction."""
from __future__ import annotations

from ... import game_maintenance
from ...game_login import LoginVerificationRequired
from ...bootstrap import QueueConnectionCache, QueueResourceCache, device_lease
from ...settings import Settings
from ...tasks import find_task
from ..config_store import prepare_task_settings, validate_toml_text
from ..logs import ConsoleTraceSession, exception_log_fields, log_context
from ..models import DeviceConfig, QueueItem, now_iso
from ..paths import config_path as resolve_config_path, validate_adb_path
from ..safety import require_config_approval
from contextlib import ExitStack, suppress
from dataclasses import replace
from typing import Any
from .. import worker as worker_bindings


class WorkerRunLoop:
    def _run_loop(self, resources: QueueResourceCache) -> None:
        final_state = 'idle'
        final_error = ''
        device = self._device
        self._start_mute_queued = False
        with log_context(device_id=device.id, store=self._log_store):
            try:
                identity = self._identity_resolver(device)
                device = replace(device, identity=identity)
                with ExitStack() as leases:
                    leases.enter_context(device_lease(identity))
                    connections = QueueConnectionCache()
                    try:
                        while True:
                            with self._lock:
                                if self._stop_requested:
                                    break
                                self._skip_requested = False
                            item = self._pop_next_item(device.id)
                            if item is None:
                                delay = self._pending_delay(device.id) if self._pending_delay else None
                                if delay is None:
                                    break
                                with self._condition:
                                    if not self._stop_requested:
                                        self._condition.wait(timeout=min(delay, 1.0))
                                continue
                            with self._lock:
                                current = self._device
                                if (current.serial, current.adb_path) == (device.serial, device.adb_path):
                                    device = replace(current, identity=device.identity)
                            if item.status == 'maintenance_wait':
                                if self._probe_game_maintenance(device, item, resources, connections):
                                    continue
                                final_state = 'maintenance_wait' if item.status == 'maintenance_wait' else 'idle'
                                break
                            self._execute_item(device, item, leases, resources, connections)
                            if item.status == 'maintenance_wait':
                                final_state = 'maintenance_wait'
                                break
                            with self._lock:
                                hold_stop = self._manual_hold_requested
                            details = (item.result or {}).get('details') or {}
                            halt = details.get('resource_stop') in ('stamina', 'soul_storage') and details.get('resource_policy') == 'stop'
                            if item.manual_input_required or hold_stop or halt:
                                break
                    finally:
                        connections.clear()
            except Exception as exc:
                final_state = 'error'
                final_error = str(exc)
                self._log_store.append(device.id, level='ERROR', logger_name='yys.console.worker', event='worker.failed',
                                       message=f'工作线程异常: {exc}', fields=exception_log_fields(exc))
            finally:
                coordinator = getattr(self, 'squads', None)
                if coordinator is not None:
                    coordinator.retire_device(device.id)
                with self._lock:
                    self._clear_active_task_locked()
                    self._in_tick = False
                    self._pause_requested = False
                    self._stop_requested = False
                    self._skip_requested = False
                    self._cut_in_skip_requested = False
                    self._manual_hold_requested = False
                    self._state = final_state
                    if final_error:
                        self._last_error = final_error
                self._emit_state()

    def _probe_game_maintenance(self, device, item, resources, connections):
        original = item.game_maintenance
        if not original:
            return False
        now = self._clock()
        ready = False
        latest = None
        verification = None
        configuration_error = None
        app = None
        try:
            account = device.accounts.get(item.account_id)
            if item.account_id and not account:
                raise ValueError('维护期间所选账号资料已移除')
            if device.accounts and not account:
                raise ValueError('多账号设备的队列项未绑定账号，需重新选择')
            path = resolve_config_path(account.config_file if account else device.config_file, self._workspace_dir)
            raw = path.read_text(encoding='utf-8-sig')
            settings = validate_toml_text(raw, path)
            settings, _ = prepare_task_settings(settings, find_task(item.task), item.times, device_serial=device.serial,
                                                safe_mode=device.safe_mode, options=item.options)
            if account:
                settings = replace(settings, account_switch=replace(settings.account_switch, channel=account.channel))
            require_config_approval(path, raw, settings, item.task)
            validate_adb_path(device.adb_path, self._workspace_dir)
            settings = replace(settings, device=replace(settings.device, serial=device.serial, adb_path=device.adb_path))
            app = self._build_device_app(device, settings, debug_images='off', trace=None, resources=resources,
                                         connections=connections)
            ready, latest = game_maintenance.probe(app.scheduler.runtime, settings, self._clock,
                                                   stopping=lambda: self._stop_requested or self._closed)
        except LoginVerificationRequired as exc:
            verification = exc
        except (ValueError, FileNotFoundError) as exc:
            configuration_error = exc
        except (OSError, RuntimeError) as exc:
            self._log_store.append(device.id, level='INFO', logger_name='yys.console.worker', event='maintenance.probe',
                                   message='维护探测暂未确认庭院', fields={'reason':type(exc).__name__})
        finally:
            if app is not None:
                try:
                    app.close()
                except (OSError, RuntimeError):
                    pass
            connections.clear()
        stopping = self._stop_requested or self._closed
        if verification and not stopping:
            task_name = item.task_name or item.task
            trace = ConsoleTraceSession(self._workspace_dir / '.maaplus/runs', device_id=device.id,
                                        log_store=self._log_store, task_name=task_name, run_id=item.run_id or None)
            try:
                with suppress(OSError, ValueError):
                    item.report_path = trace.reports.for_exception(trace, task_name, verification)
            finally:
                with suppress(OSError):
                    trace.close()
            item.run_id = trace.run_id
            item.status, item.game_maintenance, item.error = 'failed', None, str(verification)
            item.result = verification.outcome(settings.guards)
            item.finished_at = self._clock().isoformat(timespec='seconds')
        elif configuration_error is not None and not stopping:
            item.status, item.game_maintenance, item.error = 'failed', None, str(configuration_error)
            item.result = {'status': 'failed', 'reason': item.error}
            item.finished_at = self._clock().isoformat(timespec='seconds')
        elif ready and not stopping:
            item.status, item.game_maintenance, item.error = 'pending', None, ''
            item.result = None
            if item.squad_id or (item.resume_checkpoint or {}).get('uncertain_points'):
                reason = ('维护恢复后须重新核对并发起协作队伍' if item.squad_id else '维护中断了委派提交，请核对游戏内委派结果')
                item.result = {'status': 'skipped', 'reason': reason, 'details': {'manual_input_required': True}}
        else:
            item.game_maintenance = game_maintenance.retry(original, now, latest)
        with self._lock:
            self._game_wait = item.game_maintenance
        self._notify_item(device.id, item, finished=True)
        return ready and not stopping and not item.manual_input_required

    def _notify_item(self, device_id: str, item: QueueItem, *, finished: bool = False,
                     progress_in_state: bool = False) -> None:
        with self._lock:
            snapshot = QueueItem.from_dict(item.to_dict())
        if finished:
            self._on_item_finished(device_id, snapshot)
        else:
            self._on_item_updated(device_id, snapshot, progress_in_state)

    def _build_device_app(
        self, device: DeviceConfig, settings: Settings, *, debug_images: str, trace: ConsoleTraceSession,
        resources: QueueResourceCache, connections: QueueConnectionCache, squad_start=False,
    ) -> Any:
        if self._app_builder is not None:
            return self._app_builder(device=device, settings=settings, debug_images=debug_images, trace=trace)
        power = self.emulator_power if not device.safe_mode else None
        if power is not None:
            power.before_start(device)
            if squad_start:
                power.start_bound_instance(device)
        for attempt in range(2):
            try:
                app, _address, _adb = worker_bindings._build_app(settings, serial=device.serial or None, debug_images=debug_images,
                                                trace=trace, resource_loader=resources, connection_loader=connections,
                                                workspace_dir=self._workspace_dir)
            except Exception as error:
                connections.clear()
                if attempt or power is None or not power.recover_unreachable(device, error):
                    raise
            else:
                if power is not None and (attempt or not self._start_mute_queued):
                    self._start_mute_queued = power.mute_on_takeover(device)
                return app

    def _resume_after_freeze(self, device, item, checkpoint, trace):
        def stopping():
            with self._lock:
                return (self._stop_requested or self._skip_requested or self._pause_requested
                        or self._manual_hold_requested or self._closed)

        power = self.emulator_power
        if power is None or stopping():
            return
        try:
            recovered = power.recover_frozen(device, stopping=stopping)
        except Exception as error:
            self._log_store.append(device.id, level='WARNING', logger_name=__name__, task=item.task_name,
                                   event='emulator.restart_failed', run_id=trace.run_id,
                                   message='画面冻住后未能恢复已托管模拟器', fields=exception_log_fields(error))
            recovered = False
        with self._lock:
            if self._apply_stop_outcome_locked(item):
                item.finished_at = now_iso()
                return
            if not recovered:
                return
            item.resume_checkpoint = {**checkpoint, 'frozen_restarts': 1}
            item.status, item.error, item.finished_at, item.result = 'pending', '', '', None
            item.report_path = ''
            self._last_error = ''
            self._start_mute_queued = False
        trace.write('profile.anomaly', kind='SCREEN_FROZEN_RECOVERED', scene=trace.profiler.scene or 'unknown')
        self._log_store.append(device.id, level='WARNING', logger_name=__name__, task=item.task_name,
                               event='emulator.freeze_restart', run_id=trace.run_id,
                               message='已重启冻屏的模拟器，将从已结算场次继续', fields={'completed': item.completed})
