"""Historical results, evidence, account reports and the control snapshot."""
from __future__ import annotations

from ..history import (
    list_failure_images, load_archived_run_logs, load_queue_history, resolve_failure_image
)
from ..history_stats import aggregate_history_stats
from ..logs import filter_log_entries, format_log_text
from ..models import QueueItem, TERMINAL_QUEUE_STATUSES
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


class HistoryService:
    @staticmethod
    def _history_item(entry):
        from ..history_stats import failure_group
        return {**QueueItem.from_dict(entry).to_dict(), 'archived': True, 'device_id': entry.get('device_id', ''),
                'device_name': entry.get('device_name', ''), 'queue_item_id': entry.get('queue_item_id', ''),
                'failure_group': failure_group(entry) if entry.get('status') == 'failed' else ''}

    def queue_history_page(self, *, limit, offset, device_id='', task='', reason=''):
        from ..history_index import queue_page
        entries = queue_page(self.workspace_dir, device=device_id, task=task, reason=reason, limit=limit, offset=offset)
        return [self._history_item(entry) for entry in entries]

    def list_device_history(self, device_id: str) -> list[dict[str, Any]]:
        """Read saved queue results without walking the run or screenshot directories."""
        self._ensure_device(device_id)
        return [self._history_item(entry)
                for entry in self._queue_history_entries(device_id)
                if entry.get('status') in TERMINAL_QUEUE_STATUSES and entry.get('id') and entry.get('task')]

    def resource_digest(self, device_id, when=None, *, account_id=''):
        from ...persistence import Journal
        from ...settings import Settings, load
        from ...soul_capacity import CapacityLedger
        from ...telemetry import daily_digest, game_day, CHINA
        from ..paths import config_path

        device = self._ensure_device(device_id)
        when = when or self._clock()
        if when.tzinfo is None:
            when = when.replace(tzinfo=CHINA)
        start = datetime.combine(game_day(when), datetime.min.time(), tzinfo=CHINA) + timedelta(hours=6)
        account_id = self._account_for(device_id, account_id)
        root = self._device_state_root(device_id, account_id)
        if root is None:
            raise ValueError('当前设备尚未配置独立记录目录')
        entries = self._queue_history_entries(device_id, since=start.timestamp())
        if account_id:
            entries = [entry for entry in entries if entry.get('account_id') == account_id]
        report = daily_digest(Journal('daily_metrics', root), entries, when, device_id)
        threshold = Settings().guards.soul_cleanup_threshold_ratio
        account = device.accounts.get(account_id)
        try:
            guards = load(config_path(account.config_file if account else device.config_file, self.workspace_dir)).guards
            threshold = guards.soul_cleanup_threshold_ratio
        except (OSError, ValueError):
            pass
        try:
            capacity = CapacityLedger(root).forecast(threshold, when=when)
        except (OSError, ValueError):
            capacity = None
        if capacity:
            report['soul_capacity'] = capacity
        if account_id:
            report['account_id'] = account_id
        return report

    def list_history_stats(self, *, days: int, device_id: str = '') -> dict[str, Any]:
        if device_id:
            self._ensure_device(device_id)
        now = self._clock()
        since = (now - timedelta(days=days + 1)).timestamp()
        return aggregate_history_stats(self._queue_history_entries(device_id, since=since), days=days, device_id=device_id,
                                       now=self._clock(), to_local=lambda value: value.astimezone())

    def _queue_history_entries(self, device_id: str, *, since=None) -> list[dict[str, Any]]:
        with self._lock:
            pending = {
                key: completion['entry'] for key, completion in self._completions.items()
                if completion['history_pending'] and (not device_id or completion['entry']['device_id'] == device_id)
            }
        saved = (entry for entry in load_queue_history(self.workspace_dir, device_id=device_id, since=since)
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
                   for row in load_queue_history(self.workspace_dir, device_id=device_id, run_id=run_id))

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
                'server_boot_id': self.server_boot_id,
                'tasks': self.list_tasks(),
                'devices': self.list_devices(),
                'presets': self.list_presets(),
                'schedules': self.list_schedules(),
                'queues': queues,
            }
