"""Worker claims, maintenance, and time window checks."""
from __future__ import annotations

from .. import arbitration, plans
from ...notifications import TaskNotice
from ..models import QueueItem, new_id, now_iso
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from uuid import uuid4


class QueueClaims:
    def _maintenance_devices(self) -> set[str]:
        with self._lock:
            return {key for key, queue in self._queues.items() if any(q.status == 'maintenance_wait' for q in queue)}

    def _turns_snapshot(self):
        with self._lock:
            return deepcopy(self._account_turns)

    @staticmethod
    def _probe_due(item: QueueItem, now: float) -> bool:
        try:
            return datetime.fromisoformat((item.game_maintenance or {})['next_probe_at']).timestamp() <= now
        except (TypeError, KeyError, ValueError, OverflowError):
            return False

    def _pop_next_pending(self, device_id: str) -> QueueItem | None:
        with self._lock:
            if device_id in self._manual_holds:
                return None
            now = self._clock().timestamp()
            queue = self._queues.get(device_id, [])
            if wait := next((q for q in queue if q.status == 'maintenance_wait'), None):
                if (wait.game_maintenance or {}).get('auto_resume') is not False and self._probe_due(wait, now):
                    return QueueItem.from_dict(wait.to_dict())
                return None
            self._expire_windows_locked(device_id, now)
            if any(self._drain_blocked(item) for item in queue):
                return None
            indices = []
            for index, item in enumerate(self._queues.get(device_id, ())):
                if item.status != 'pending' or item.not_before > now or self._drain_blocked(item):
                    continue
                until = self.runtime_limits.blocked_until(self._devices[device_id], item.account_id)
                if until:
                    if item.runtime_hold_until != until:
                        self._handle_item_updated(device_id, replace(item, runtime_hold_until=until))
                        self._notify_runtime_limit(device_id, item)
                    continue
                if self._held_predecessor(item, queue):
                    continue
                indices.append(index)
            if indices:
                queue = self._queues[device_id]
                if any(queue[i].priority or queue[i].deadline_at or queue[i].drained_for for i in indices):
                    # A plan's own steps retain their declared order and resource dependencies.
                    groups = set()
                    candidates = []
                    for i in indices:
                        group = queue[i].group_id
                        if group and group in groups:
                            continue
                        groups.add(group)
                        candidates.append(i)
                    recent = self._account_turns.get(device_id, {})
                    index = min(candidates, key=lambda i: arbitration.rank(queue[i], i, recent))
                else:
                    index = indices[0]
                return self._claim_item_locked(device_id, index, run_id=uuid4().hex)
        return None

    def _drain_blocked(self, item):
        return bool(item.status == 'pending' and item.drained_for and self.scheduler.waiting_for_handoff(item.drained_for)
                    and not self._occurrence_delivered(item.drained_for))

    @staticmethod
    def _held_predecessor(item, queue):
        return item.group_id and any(q.status == 'pending' and q.group_id == item.group_id and q.round == item.round
                                     and (q.drained_for or q.runtime_hold_until) and q.plan_index < item.plan_index for q in queue)

    def _expire_windows_locked(self, device_id, now):
        for item in list(self._queues.get(device_id, ())):
            if (item.status == 'pending' and item.deadline_at
                    and datetime.fromisoformat(item.deadline_at).timestamp() <= now):
                result = {'status': 'window_missed', 'reason': '活动执行窗口已截止', 'details': {}}
                self._handle_item_finished(device_id, replace(item, status='window_missed', result=result,
                                                              finished_at=self._clock().isoformat(timespec='seconds')))

    def _notify_runtime_limit(self, device_id, item):
        if not self.runtime_limits.notify_once(device_id, item.account_id):
            return
        reason = '已达到每日运行时间上限，剩余任务保留至下一个游戏日'
        self.log_store.append(device_id, level='INFO', logger_name='yys.console', task=item.task_name,
                              event='runtime.limit', message=reason)
        self.notifications.publish(TaskNotice(item.task_name, 'runtime_limit', self._clock().isoformat(), reason=reason,
            task_key=item.task, device_id=device_id, device_name=self._devices[device_id].name),
            lambda error: self._report_push_error({'device_id': device_id, 'task_name': item.task_name}, error))

    def _pending_delay(self, device_id: str) -> float | None:
        with self._lock:
            queue = self._queues.get(device_id, ())
            if (device_id in self._manual_holds
                    or any(q.status == 'maintenance_wait' or self._drain_blocked(q) for q in queue)):
                return None
            due = min((q.not_before for q in queue if q.status == 'pending' and not q.runtime_hold_until
                       and not self._held_predecessor(q, queue)), default=None)
            return max(0., due - self._clock().timestamp()) if due is not None else None

    def _claim_item_locked(self, device_id: str, index: int, *, run_id: str) -> QueueItem:
        items = self._queues[device_id]
        previous = items[index]
        if previous.drained_for:
            self.pool.get(device_id).request_soft_drain('')
        recent = self._account_turns.get(device_id, {})
        if previous.account_id:
            self._account_turns[device_id] = {**recent, previous.account_id: max(recent.values(), default=0) + 1}
        plan = self._plan_runs.get(previous.group_id)
        reserved = (plan or {}).get('budget_reserved', 0)
        if previous.resume_checkpoint is not None:
            reason, times, battle_limit = '', previous.times, previous.budget_battle_limit
        else:
            reason, times, battle_limit = plans.admission(plan, previous)
        skip = previous.result if (previous.result or {}).get('details', {}).get('policy_skip') else None
        if reason:
            skip = {'status': 'skipped', 'reason': reason, 'details': {'policy_skip': True}}
        stamina_limit = previous.budget_stamina_limit
        if previous.task in plans.POINT_COST_TASKS and plan and previous.resume_checkpoint is None:
            if previous.account_id in plan.get('stamina_empty_accounts', ()):
                stamina_limit = 0
            elif plan.get('max_stamina_budget') is not None:
                stamina_limit = plan.get('budget_reserved', 0) - reserved
        items[index] = replace(previous, times=times, budget_battle_limit=battle_limit, budget_stamina_limit=stamina_limit,
                               result=skip or previous.result, status='running', drained_for='', runtime_hold_until=0,
                               on_no_stamina=(plan or {}).get('on_no_stamina'), attempt_id=new_id('attempt'), started_at=now_iso(),
                               run_id=run_id, confirmed_challenge=None, run_parameters=None)
        try:
            snapshot = self._save_queues_locked()[device_id]
        except BaseException:
            items[index] = previous
            self._account_turns[device_id] = recent
            if plan is not None:
                plan['budget_reserved'] = reserved
            raise
        claimed = QueueItem.from_dict(deepcopy(snapshot[index]))
        # Enqueue the update while locked so later queue writes are published in order.
        self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return claimed
