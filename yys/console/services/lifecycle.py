"""Background maintenance and device reports."""
from __future__ import annotations

from ...notifications import PushError, TaskNotice
from ...persistence import Journal
from datetime import datetime, timedelta
from typing import Any
import sqlite3
from .common import logger


class LifecycleService:
    def _health_activity(self):
        with self._lock:
            queues = {key: len(items) for key, items in self._queues.items()}
        return {'log_entries': self.log_store.entry_count(), 'queue_items': sum(queues.values()),
                'queues': queues, 'orphan_workers': self.pool.orphan_workers()}

    def _publish_cleanup(self, result: dict[str, Any]) -> None:
        self.broadcaster.publish({'type': 'cleanup_finished',
                                  'result': {k: v for k, v in result.items() if k != 'actions'}})

    def _emit_missed_notices(self) -> None:
        missed = self.scheduler.list_state().get('missed') or []
        for entry in missed:
            self.broadcaster.publish({'type': 'schedule_missed', **entry})

    def _send_daily_digests(self):
        from ...telemetry import game_day, CHINA
        config = self.notifications.config_snapshot()
        if not config.enabled or not config.daily_digest_at:
            return
        when = self._clock().astimezone(CHINA)
        date = game_day(when)
        hour, minute = map(int, config.daily_digest_at.split(':'))
        due = datetime.combine(date + timedelta(days=int(hour < 6)), datetime.min.time(), tzinfo=CHINA)
        if when < due.replace(hour=hour, minute=minute):
            return
        day = date.isoformat()
        with self._lock:
            devices = [device for device in self._devices.values() if device.enabled]
        for device in devices:
            for account_id in device.accounts or ('',):
                try:
                    self._queue_device_digest(device, account_id, when, day)
                except (OSError, ValueError, sqlite3.Error, PushError, KeyError):
                    logger.warning('暂时无法为设备 %s 生成资源日报', device.id)

    def _queue_device_digest(self, device, account_id, when, day):
        from ...telemetry import format_digest

        root = self._device_state_root(device.id, account_id)
        if root is None:
            return
        key = device.id, account_id, day
        sent = Journal('digest_sent', root)
        with self._lock:
            if key in self._digests_inflight or sent.read().get('day') == day:
                return
            self._digests_inflight.add(key)

        def settled(status):
            with self._lock:
                try:
                    if status == 'sent' and sent.read().get('day', '') <= day:
                        sent.write({'day': day})
                except (OSError, ValueError):
                    logger.warning('暂时无法记录设备 %s 的日报回执', device.id)
                finally:
                    self._digests_inflight.discard(key)

        accepted = False
        try:
            report = self.resource_digest(device.id, when, account_id=account_id)
            name = f'{device.name} · {device.accounts[account_id].name}' if account_id else device.name
            notice = TaskNotice('每日资源战报', 'done', when.isoformat(), task_key='daily_digest',
                                reason=format_digest(report), device_id=device.id, device_name=name)
            destination = self.notifications.destination_for(notice)
            if destination:
                accepted = self.notifications.publish(notice, logger.warning, destination=destination, on_settled=settled)
        finally:
            if not accepted:
                settled('pending')
