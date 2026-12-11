"""Device execution, screenshots, and manual input."""
from __future__ import annotations

from ...diagnostics import ManualResumeCheck
from ..device_input import DeviceInput
from ..models import DeviceConfig, now_iso
from ..worker import serialized_lifecycle
from copy import deepcopy
from dataclasses import replace
from typing import Any
from .common import QueueEditConflict


class DeviceControls:
    def _has_runnable_items(self, device_id: str) -> bool:
        with self._lock:
            return device_id not in self._manual_holds and any(
                item.status == 'pending' for item in self._queues.get(device_id, ()))

    @serialized_lifecycle
    def dismiss_manual_hold(self, device_id: str, run_id: str) -> dict[str, bool]:
        self._ensure_device(device_id)
        with self._lock:
            hold = self._manual_holds.get(device_id)
            if not hold or hold['run_id'] != run_id:
                raise QueueEditConflict('待手动处理的记录已更新，请刷新设备状态')
            del self._manual_holds[device_id]
            try:
                self._save_queues_locked()
            except Exception:
                self._manual_holds[device_id] = hold
                raise
            self._publish_manual_hold_locked(device_id)
        return {'ok': True}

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
            wait = next((q for q in self._queues.get(device_id, ()) if q.status == 'maintenance_wait'), None)
            if wait is not None and wait.game_maintenance:
                if wait.game_maintenance.get('auto_resume') is False:
                    with self._queue_edit(device_id):
                        wait.game_maintenance.pop('auto_resume', None)
                if not self._probe_due(wait, self._clock().timestamp()):
                    return {**state, 'state': 'maintenance_wait', 'game_maintenance': deepcopy(wait.game_maintenance)}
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
        self._hold_maintenance_probes(device_id)
        worker.stop(wait=wait)
        self._hold_maintenance_probes(device_id)
        return worker.status_snapshot()

    def _hold_maintenance_probes(self, device_id):
        with self._lock:
            for item in self._queues.get(device_id, ()):
                if item.status == 'maintenance_wait' and item.game_maintenance:
                    if item.game_maintenance.get('auto_resume') is not False:
                        with self._queue_edit(device_id):
                            item.game_maintenance['auto_resume'] = False
                    break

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

    def send_device_input(self, device_id: str, gesture: DeviceInput, **options) -> dict[str, Any]:
        self._ensure_device(device_id)
        return self.pool.get(device_id).send_input(gesture, **options)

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
