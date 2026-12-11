"""Plan creation, round progression, and task presets."""
from __future__ import annotations

from .. import plans
from ...tasks import INTERNAL_TASK_KEYS, find_task, validate_task_times
from ..completions import countdown_due
from ..models import QueueItem, QueuePreset, TERMINAL_QUEUE_STATUSES, new_id
from typing import Any


class PresetService:
    def _flatten_plan_items(self, preset: QueuePreset) -> list[dict[str, Any]]:
        flat: list[dict[str, Any]] = []
        for entry in preset.items:
            find_task(str(entry.get('task') or ''))
            flat.append(dict(entry))
        return flat

    def _open_run(self, runs: dict[str, dict[str, Any]], preset: QueuePreset, device_id: str, *,
                  rounds: int, schedule_id: str, occurrence_id: str, account_id: str = '') -> list[QueueItem]:
        """Start a plan run and return the queue items of its first round."""
        items = self._flatten_plan_items(preset)
        for entry in items:
            bound = self._account_for(device_id, entry.get('account_id') or account_id)
            if bound:
                entry['account_id'] = bound
            validate_task_times(find_task(entry['task']).key, entry.get('times'))
        run = plans.new_run(name=preset.name, items=items, rounds=rounds,
                            rest=preset.rest, device_id=device_id, schedule_id=schedule_id, rng=self._rng)
        run.update(on_no_stamina=preset.on_no_stamina, on_task_failed=preset.on_task_failed,
                   max_stamina_budget=preset.max_stamina_budget)
        group_id = new_id('plan')
        runs[group_id] = run
        return [self._make_item(find_task(e['task']), e.get('times'), e.get('options'), schedule_id,
                                occurrence_id, group=(group_id, run), plan_index=e['plan_index'])
                for e in plans.round_entries(run, now=self._clock(), rng=self._rng)]

    def _advance_plan_locked(self, device_id: str, item: QueueItem) -> tuple[str, str, str] | None:
        """A plan task ended: when it was the round's last one, queue the next round in its place."""
        run = self._plan_runs.get(item.group_id) if item.group_id else None
        if run is None:
            return None
        now = self._clock()
        guild_due = countdown_due(item.to_dict()) if item.task == 'guild' else None
        plans.note_finished(run, item, now=now, guild_due=guild_due)
        queue = self._queues.get(device_id, [])
        if item.task in ('exploration', 'personal'):
            def make(task, times, options, plan_index):
                copy = self._make_item(find_task(task), times, {k: v for k, v in (options or {}).items() if k != 'rest_s'},
                                       item.schedule_id, item.occurrence_id, group=(item.group_id, run), plan_index=plan_index)
                copy.cut_in = bool(run.get('cut_in'))
                return copy
            plans.ticket_followups(run, item, queue, due=countdown_due(item.to_dict()), make=make)
        if any(q.group_id == item.group_id and q.status not in TERMINAL_QUEUE_STATUSES for q in queue):
            return None
        name, done_round, rounds = run['name'], run['round'], run['rounds']
        if run.get('broken'):
            del self._plan_runs[item.group_id]
            if rounds != 1:
                return ('WARNING', name, f'「{name}」停在第 {done_round}/{rounds or "∞"} 轮：{run["broken"]}，不再继续循环')
            return None
        if rounds and done_round >= rounds:
            del self._plan_runs[item.group_id]
            return ('INFO', name, f'「{name}」{rounds} 轮全部完成') if rounds > 1 else None
        run['round'] = done_round + 1
        entries = plans.round_entries(run, now=now, rng=self._rng)
        new_items = [self._make_item(find_task(e['task']), e.get('times'), e.get('options'),
                                     run.get('schedule_id', ''), item.occurrence_id,
                                     group=(item.group_id, run), plan_index=e['plan_index'])
                     for e in entries]
        for new_item in new_items:
            new_item.cut_in = bool(run.get('cut_in'))
        if not new_items:
            del self._plan_runs[item.group_id]
            return None
        last = max((i for i, q in enumerate(queue) if q.group_id == item.group_id), default=None)
        if last is None:
            last = next((i for i, q in enumerate(queue) if q.status == 'pending'), len(queue)) - 1
        queue[last + 1:last + 1] = new_items
        if run.get('compact'):
            # Results are already archived in run history. Continuous loops keep only one
            # round in the live queue instead of growing memory and queues.json forever.
            queue[:] = [q for q in queue if q.group_id != item.group_id or q.status not in TERMINAL_QUEUE_STATUSES]
        rest = new_items[0].options.get('rest_s')
        tail = f'，先随机休息 {rest} 秒' if rest else ''
        return ('INFO', name, f'「{name}」第 {run["round"]}/{rounds or "∞"} 轮开始{tail}')

    def _is_looping(self, device_id: str) -> bool:
        with self._lock:
            device = self._devices.get(device_id)
            return bool(device and device.queue_loop)

    def _rotate_loop_locked(self, device_id: str, item: QueueItem, plan=None) -> tuple[str, str] | None:
        """Queue loop: a finished task leaves the live queue and a fresh copy waits at the end.

        Only ordinary tasks loop. Scheduled and cut-in tasks run once (their schedule adds them
        again), and tasks of a multi-round plan follow the plan's own rounds. A failure stops the
        loop, since repeating a stuck task only repeats the error; a stop keeps the loop on.
        Returns ('stop', reason) when the loop must be switched off, ('requeued', '') when a copy
        was added, or None.
        """
        device = self._devices.get(device_id)
        if device is None or not device.queue_loop:
            return None
        if item.squad_id or item.refill_attempted or ((item.result or {}).get('details') or {}).get('policy_skip'):
            return None
        # A free-standing copy would discard the plan's remaining allowance and execution conditions.
        if plan and (plan.get('max_stamina_budget') is not None or plan.get('on_no_stamina') or
                     plan.get('on_task_failed') or any(e.get('only_if') for e in plan['items'])):
            return None
        if item.status == 'failed':
            return ('stop', f'「{item.task_name}」执行失败，已关闭队列循环')
        if item.status not in ('done', 'skipped') or item.manual_input_required:
            return None
        if item.task in ('guild', 'personal') and countdown_due(item.to_dict()) is not None:
            return None
        if item.task == 'exploration' and ((item.result or {}).get('details') or {}).get('tickets_full') is True:
            return None
        queue = self._queues.setdefault(device_id, [])
        stored = next((q for q in queue if q.id == item.id), item)  # keeps the live plan round count
        if stored.schedule_id or stored.occurrence_id or stored.cut_in:
            return None
        if stored.task in INTERNAL_TASK_KEYS or (stored.group_id and stored.rounds != 1):
            return None
        spec = find_task(item.task)
        if spec is None:
            return None
        options = {key: value for key, value in item.options.items() if key != 'rest_s'}
        copy = self._make_item(spec, item.times, options, '', '')
        copy.account_id = item.account_id
        queue[:] = [q for q in queue if q.id != item.id]
        queue.append(copy)
        return ('requeued', '')

    def set_queue_loop(self, device_id: str, enabled: bool) -> dict[str, Any]:
        """Turn the queue loop on or off; turning it off lets the current tasks finish once."""
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self._lock:
            device = self._devices.get(device_id)
            if device is None:
                raise KeyError(f'Unknown device: {device_id}')
            if device.queue_loop != enabled:
                device.queue_loop = enabled
                try:
                    self._save_devices_locked()
                except BaseException:
                    device.queue_loop = not enabled
                    raise
            result = device.to_dict()
        self.broadcaster.publish({'type': 'devices_updated'})
        return result

    def list_presets(self) -> list[dict[str, Any]]:
        with self._lock:
            return [preset.to_dict() for preset in self._presets.values()]

    def save_preset(self, name: str, items: list[dict[str, Any]], *, preset_id: str = '',
                    rounds: int = 1, rest: bool = False, description: str = '', operator: bool = False,
                    on_no_stamina=None, on_task_failed=None, max_stamina_budget=None) -> dict[str, Any]:
        from .. import service as service_bindings

        clean_name = name.strip()
        if not clean_name:
            raise ValueError('预设名称不能为空')
        if not items:
            raise ValueError('请添加至少一项任务')
        if type(rounds) is not int or rounds < 1:
            raise ValueError('循环轮数必须是正整数')
        if type(rest) is not bool:
            raise ValueError('rest must be boolean')
        normalized_items = plans.validate_preset_items(items)
        pid = preset_id.strip() or new_id('preset')
        with self._lock:
            if operator:
                targets = [rule for rule in self.scheduler.list_state()['rules']
                           if rule['target_type'] == 'preset' and rule['target_key'] == pid]
                if not targets:
                    self._check_operator_entries('', normalized_items, on_no_stamina=on_no_stamina)
                for rule in targets:
                    self._check_operator_entries(rule['device_id'], normalized_items,
                                                 account_id=rule.get('account_id', ''), on_no_stamina=on_no_stamina)
            previous = self._presets.get(pid)
            preset = QueuePreset(id=pid, name=clean_name, items=normalized_items,
                                 created_at=previous.created_at if previous else service_bindings.now_iso(),
                                 rounds=rounds, rest=rest, description=str(description or '')[:300],
                                 on_no_stamina=on_no_stamina, on_task_failed=on_task_failed, max_stamina_budget=max_stamina_budget)
            self._presets[pid] = preset
            try:
                self._save_queues_locked()
            except Exception:
                if previous is None:
                    self._presets.pop(pid)
                else:
                    self._presets[pid] = previous
                raise
            self.broadcaster.publish({'type': 'presets_updated', 'presets': self.list_presets()})
            self._refresh_schedule_retries_locked()
            if self.scheduler.sync_preset_rule_names(pid, clean_name, old_name=previous.name if previous else ''):
                self._publish_schedules()
        return preset.to_dict()

    def delete_preset(self, preset_id: str) -> None:
        with self._lock:
            if preset_id not in self._presets:
                raise KeyError(f'Unknown preset: {preset_id}')
            for rule in self.scheduler.list_state()['rules']:
                if rule['target_type'] == 'preset' and rule['target_key'] == preset_id:
                    raise ValueError(f'定时「{rule["name"]}」引用了这个方案。请先修改或删除该定时。')
            previous = self._presets
            self._presets = {key: preset for key, preset in previous.items() if key != preset_id}
            try:
                self._save_queues_locked()
            except Exception:
                self._presets = previous
                raise
            self.broadcaster.publish({'type': 'presets_updated', 'presets': self.list_presets()})

    def apply_preset(self, device_id: str, preset_id: str, *, occurrence_id: str = '', account_id: str = '',
                     front: bool = False, schedule_id: str = '', cut_in: bool = False, operator: bool = False) -> list[dict[str, Any]]:
        """Queue the first round of a plan; later rounds follow as each round ends."""
        self._ensure_device(device_id)
        if account_id:
            self._account_for(device_id, account_id)
        with self._lock:
            preset = self._presets.get(preset_id)
            if preset is None:
                raise KeyError(f'Unknown preset: {preset_id}')
        if operator:
            self._check_operator_entries(device_id, preset.items, account_id=account_id, on_no_stamina=preset.on_no_stamina)
        runs: dict[str, dict[str, Any]] = {}
        items = self._open_run(runs, preset, device_id, rounds=preset.rounds, schedule_id=schedule_id,
                               occurrence_id=occurrence_id, account_id=account_id)
        self._mark_cut_in(items, runs, cut_in)
        return self._commit_items(device_id, items, runs, occurrence_id=occurrence_id, front=front)
