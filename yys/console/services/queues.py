"""Queue creation and resource recovery."""
from __future__ import annotations

from .. import arbitration, plans
from ...adb import serial_key
from ...settings import Settings
from ...tasks import (
    REMAINING_QUEUE_KEYS, find_task, strip_retired_options, validate_task_options,
    validate_task_times
)
from ..config_store import prepare_task_settings, validate_toml_text
from ..models import QueueItem, TERMINAL_QUEUE_STATUSES, new_id, now_iso
from ..paths import config_path as resolve_config_path
from ..safety import OperatorOptionsDenied, check_operator_overrides, require_config_approval
from ..scheduler import ScheduleDeferred
from ..squad import SquadMember
from ..worker import serialized_lifecycle
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from typing import Any
from .common import QueueEditConflict


class QueueService:
    def get_queue(self, device_id: str) -> list[dict[str, Any]]:
        self._ensure_device(device_id)
        with self._lock:
            return [item.to_dict() for item in self._queues.get(device_id, [])]

    def _check_operator_entries(self, device_id, entries, *, account_id='', on_no_stamina=None):
        refill = on_no_stamina == 'refill_from_stamina_box'
        overrides = [entry for entry in entries if entry.get('options') or refill]
        if overrides:
            profiles = {}
            for entry in overrides:
                if device_id and (aid := self._account_for(device_id, entry.get('account_id') or account_id)):
                    path = resolve_config_path(self._ensure_device(device_id).accounts[aid].config_file, self.workspace_dir)
                else:
                    path = self._config_path_for(device_id=device_id)
                if path not in profiles:
                    try:
                        profiles[path] = validate_toml_text(path.read_text(encoding='utf-8-sig'), path)
                    except FileNotFoundError:
                        profiles[path] = Settings()
                settings = profiles[path]
                if refill and settings.guards.on_no_stamina != on_no_stamina:
                    raise OperatorOptionsDenied('自动领取体力食盒需由本机管理员开启')
                if entry.get('options'):
                    check_operator_overrides(settings, entry['task'], entry.get('times'), entry['options'])

    def enqueue(
        self,
        device_id: str,
        *,
        task: str,
        times: int | None = None,
        options: dict[str, Any] | None = None,
        account_id: str = '',
        schedule_id: str = '',
        occurrence_id: str = '',
        front: bool = False,
        operator: bool = False,
        priority: int | None = None, window_end_hhmm: str = '', deadline_minutes: int | None = None,
    ) -> dict[str, Any]:
        added = self.enqueue_batch(
            device_id, [{'task': task, 'times': times, 'options': options, 'account_id': account_id,
                         'priority': priority, 'window_end_hhmm': window_end_hhmm, 'deadline_minutes': deadline_minutes}],
            schedule_id=schedule_id, occurrence_id=occurrence_id, front=front, operator=operator,
        )
        return added[0] if added else {}

    def _prepare_squad_member(self, spec, times, row, *, leader, size):
        device = self._ensure_device(row['device_id'])
        account = device.accounts.get(row['account_id'])
        if (account is None or (row.get('character_name') or account.role) != account.role
                or device.safe_mode or not device.enabled or not serial_key(device.serial)
                or device.queue_loop or device.id in self._manual_holds):
            raise ValueError('队员须绑定独立、已启用且可以运行的设备和角色')
        status = self.pool.get(device.id).status_snapshot()['state']
        if status not in ('idle', 'error') or any(
                q.status not in TERMINAL_QUEUE_STATUSES for q in self._queues.get(device.id, ())):
            raise QueueEditConflict('请先完成参与设备的现有队列')
        path = resolve_config_path(account.config_file, self.workspace_dir)
        raw = path.read_text(encoding='utf-8-sig')
        settings = validate_toml_text(raw, path)
        effective, _ = prepare_task_settings(settings, spec, times, device_serial=device.serial)
        require_config_approval(path, raw, effective, spec.key)
        config = getattr(effective, spec.key)
        role = getattr(config, 'role' if spec.key == 'team' else 'mode')
        automatic = ((config.auto_invite or config.invite_friends) and config.create_room if leader
                     else config.accept_invites == 'auto_trusted')
        if (role != ('leader' if leader else 'member') or not automatic
                or (spec.key == 'team' and config.size != size)):
            raise ValueError('请在每个账号配置中确认分工、组队人数和可信邀请方式')
        return device, account, config, SquadMember(device.id, account.id, account.role, sha256(raw.encode()).hexdigest())

    @serialized_lifecycle
    def launch_squad(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict) or payload.keys() - {'task', 'members', 'times'}:
            raise ValueError('协作组队参数无效')
        task = payload.get('task')
        rows = payload.get('members')
        times = payload.get('times')
        if (task not in ('team', 'qiling') or not isinstance(rows, list)
                or len(rows) not in ((2, 3) if task == 'team' else (2,))):
            raise ValueError('请选择组队副本或契灵，并绑定对应人数的设备')
        if type(times) is not int or times < 1:
            raise ValueError('请为全队指定共同的挑战次数')
        validate_task_times(task, times)
        spec = find_task(task)
        members, configs, items = [], [], {}
        endpoints: set[str] = set()
        identities: set[str] = set()
        with self._config_lock, self._lock:
            for i, row in enumerate(rows):
                if (not isinstance(row, dict) or row.keys() - {'device_id', 'account_id', 'character_name'}
                        or not isinstance(row.get('device_id'), str) or not isinstance(row.get('account_id'), str)):
                    raise ValueError('请为每位队员选择设备和账号')
                device, account, config, member = self._prepare_squad_member(spec, times, row, leader=i == 0, size=len(rows))
                endpoint = serial_key(device.serial)
                identity = device.identity or endpoint
                if device.id in items or endpoint in endpoints or identity in identities:
                    raise ValueError('队员须绑定独立、已启用且可以运行的设备和角色')
                endpoints.add(endpoint)
                identities.add(identity)
                if any(name == account.role or (peer.channel, peer.login_id) == (account.channel, account.login_id)
                       for peer, name in configs):
                    raise ValueError('协作设备必须使用不同的登录账号和游戏昵称')
                members.append(member)
                configs.append((account, account.role))
                items[device.id] = (self._make_item(spec, times, {}, '', ''), config)
            effective_configs = [config for _, config in items.values()]
            lead = effective_configs[0]
            target = (lambda c: c.dungeon) if task == 'team' else (lambda c: (c.target, c.targets))
            if (set(lead.trusted_friends) != {member.character_name for member in members[1:]}
                    or any(set(c.trusted_friends) != {members[0].character_name} or target(c) != target(lead)
                           for c in effective_configs[1:])):
                raise ValueError('队员目标必须一致，可信好友需与本队角色逐一对应')
            group_id = self.pool.squads.create(members)
            for member in members:
                item, _ = items[member.device_id]
                item.account_id = member.account_id
                item.squad_id = group_id
                self._queues.setdefault(member.device_id, []).append(item)
            try:
                queues = self._save_queues_locked()
            except BaseException:
                for member in members:
                    self._queues[member.device_id].pop()
                self.pool.squads.abort(group_id)
                raise
            for member in members:
                self.broadcaster.publish({'type': 'queue_updated', 'device_id': member.device_id,
                                          'items': queues[member.device_id]})
        try:
            for member in members:
                self.start_device(member.device_id)
        except BaseException:
            self.pool.squads.abort(group_id)
            raise
        return {'id': group_id, 'state': 'joining', 'members': [
            {'device_id': m.device_id, 'account_id': m.account_id, 'character_name': m.character_name} for m in members]}

    def enqueue_batch(
        self,
        device_id: str,
        entries: list[dict[str, Any]],
        *,
        schedule_id: str = '',
        occurrence_id: str = '',
        front: bool = False,
        cut_in: bool = False,
        operator: bool = False,
    ) -> list[dict[str, Any]]:
        """Validate everything, then add all items with one save: all of the batch or none.

        With an occurrence_id (a schedule firing), a batch already in the queue is not added
        again; the call returns an empty list. `front` puts the batch ahead of everything still
        waiting (right after what is running).
        """
        self._ensure_device(device_id)
        items: list[QueueItem] = []
        runs: dict[str, dict[str, Any]] = {}
        for entry in entries:
            task, times, options = entry['task'], entry.get('times'), entry.get('options')
            spec = find_task(task)
            if spec is None:
                raise ValueError(f'未知任务: {task}')
            validate_task_times(spec.key, times)
            options = validate_task_options(spec.key, options)
            row = self._make_item(spec, times, options, schedule_id, occurrence_id)
            priority, end, minutes = entry.get('priority'), entry.get('window_end_hhmm', ''), entry.get('deadline_minutes')
            arbitration.validate(priority, end, minutes)
            if priority:
                row.priority = priority
            if end or minutes:
                row.deadline_at = arbitration.deadline(self._clock(), end, minutes)
            if absolute := entry.get('deadline_at'):
                if not isinstance(absolute, str) or datetime.fromisoformat(absolute).tzinfo is None:
                    raise ValueError('截止时间必须包含时区')
                row.deadline_at = absolute
            row.account_id = self._account_for(device_id, entry.get('account_id', ''))
            items.append(row)
        if operator:
            self._check_operator_entries(device_id, [dict(task=i.task, times=i.times, options=i.options, account_id=i.account_id) for i in items])
        self._mark_cut_in(items, runs, cut_in)
        return self._commit_items(device_id, items, runs, occurrence_id=occurrence_id, front=front)

    @staticmethod
    def _mark_cut_in(items: list[QueueItem], runs: dict[str, dict[str, Any]], cut_in: bool) -> None:
        """Remember on each item (and on later plan rounds) that a schedule cut it in."""
        if not cut_in:
            return
        for item in items:
            item.cut_in = True
        for run in runs.values():
            run['cut_in'] = True

    def _make_item(self, spec, times, options, schedule_id: str, occurrence_id: str, *,
                   group: tuple[str, dict[str, Any]] | None = None, plan_index: int = -1) -> QueueItem:
        item = QueueItem(
            id=new_id('q'), task=spec.key, task_name=spec.name,
            times=int(times) if times is not None else None,
            options=strip_retired_options(spec.key, dict(options or {})),
            status='pending', created_at=now_iso(), schedule_id=schedule_id, occurrence_id=occurrence_id,
            group_id=group[0] if group else '', group_name=group[1]['name'] if group else '',
            round=group[1]['round'] if group else 0, rounds=group[1]['rounds'] if group else 0,
            plan_index=plan_index,
            account_id=(group[1]['items'][plan_index].get('account_id', '') if group and plan_index >= 0 else ''),
        )
        if schedule_id and hasattr(self, 'scheduler') and (rule := self.scheduler.get_rule(schedule_id)):
            if rule.priority or rule.window_end_hhmm or rule.deadline_minutes:
                item.priority = rule.priority or arbitration.tier(rule.target_key)
            stamp = occurrence_id.partition('@')[2]
            if stamp and (rule.window_end_hhmm or rule.deadline_minutes):
                try:
                    due = datetime.fromisoformat(stamp)
                except ValueError:
                    due = self._clock()
                item.deadline_at = arbitration.deadline(due, rule.window_end_hhmm, rule.deadline_minutes, rule.timezone)
        return item

    def _commit_items(self, device_id: str, items: list[QueueItem], runs: dict[str, dict[str, Any]], *,
                      occurrence_id: str, front: bool) -> list[dict[str, Any]]:
        with self._lock:
            if occurrence_id and items and items[0].schedule_id and device_id in self._maintenance_devices():
                raise ScheduleDeferred
            if occurrence_id and any(item.occurrence_id == occurrence_id
                                     for queue in self._queues.values() for item in queue):
                return []
            queue = self._queues.setdefault(device_id, [])
            if (occurrence_id and not runs and len(items) == 1 and items[0].task == 'guild'
                    and any(item.task == 'guild' and item.status not in TERMINAL_QUEUE_STATUSES for item in queue)):
                return []
            position = len(queue)
            if front:
                position = next((i for i, old in enumerate(queue) if old.status == 'pending'), len(queue))
            queue[position:position] = items
            self._plan_runs.update(runs)
            try:
                snapshot = self._save_queues_locked()[device_id]
            except BaseException:
                del queue[position:position + len(items)]
                for group_id in runs:
                    self._plan_runs.pop(group_id, None)
                raise
            self.broadcaster.publish({'type': 'queue_updated', 'device_id': device_id, 'items': snapshot})
        return [item.to_dict() for item in items]

    def _handle_resource_policy_locked(self, device_id: str, item: QueueItem) -> None:
        details = (item.result or {}).get('details') or {}
        queue = self._queues[device_id]
        if item.task == 'soul_cleanup' and item.cleanup_attempted and details.get('cleared') is not True:
            for q in queue:
                if q.status == 'pending' and q.resume_after_cleanup == item.id:
                    q.result = {'status': 'skipped', 'reason': '御魂整理未确认腾出容量',
                                'details': {'policy_skip': True}}
            return
        remaining = item.times
        if remaining is None and item.task in REMAINING_QUEUE_KEYS:
            remaining = (item.run_parameters or {}).get('times')
        if remaining is not None:
            remaining = max(0, remaining - item.completed)
        if details.get('resource_stop') == 'soul_storage':
            if (item.cleanup_attempted or item.task == 'soul_cleanup' or details.get('resource_policy') != 'cleanup_once'
                    or remaining == 0):
                return
            cleanup = self._make_item(find_task('soul_cleanup'), None, {}, item.schedule_id, item.occurrence_id)
            cleanup.group_id, cleanup.group_name, cleanup.account_id = item.group_id, item.group_name, item.account_id
            cleanup.squad_id, cleanup.squad_recovery = item.squad_id, bool(item.squad_id)
            cleanup.round, cleanup.rounds, cleanup.cleanup_attempted = item.round, item.rounds, True
            retry = replace(item, id=new_id('q'), cleanup_attempted=True, resume_after_cleanup=cleanup.id)
            self._reset_queue_attempt(retry)
            retry.times = remaining
            position = next((i for i, q in enumerate(queue) if q.status == 'pending'), len(queue))
            queue[position:position] = [cleanup, retry]
            return
        depleted = details.get('resource_stop') == 'stamina'
        refill_failed = (item.task == 'stamina_box' and item.refill_attempted and details.get('refilled') is not True)
        if not depleted and not refill_failed:
            return
        policy = details.get('resource_policy', 'skip_stamina_tasks')
        if policy == 'stop':
            return
        group = self._plan_runs.get(item.group_id)
        if (policy == 'refill_from_stamina_box' and not item.refill_attempted and remaining != 0
                and (not group or item.account_id not in group.get('refilled_accounts', ()))):
            if group:
                group.setdefault('refilled_accounts', []).append(item.account_id)
            followup = self._make_item(find_task('stamina_box'), None, {}, item.schedule_id, item.occurrence_id)
            followup.group_id, followup.group_name = item.group_id, item.group_name
            followup.round, followup.rounds, followup.refill_attempted = item.round, item.rounds, True
            followup.account_id = item.account_id
            followup.squad_id, followup.squad_recovery = item.squad_id, bool(item.squad_id)
            retry = replace(item, id=new_id('q'), refill_attempted=True)
            self._reset_queue_attempt(retry)
            retry.times = remaining
            position = next((i for i, q in enumerate(queue) if q.status == 'pending'), len(queue))
            queue[position:position] = [followup, retry]
            return
        if group and item.account_id not in group.get('stamina_empty_accounts', ()):
            group.setdefault('stamina_empty_accounts', []).append(item.account_id)
        reason = '体力食盒未补充体力' if refill_failed else '体力已耗尽'
        for index, pending in enumerate(queue):
            if pending.status == 'pending' and pending.task in plans.STAMINA_TASKS and pending.account_id == item.account_id:
                if pending.task == 'delegation':
                    pending.budget_stamina_limit = 0
                    continue
                queue[index] = replace(pending, result={'status': 'skipped', 'reason': reason,
                                                      'details': {'policy_skip': True}})
