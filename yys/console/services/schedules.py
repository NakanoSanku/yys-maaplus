"""Schedule dispatch, recurring rules, and retry policy."""
from __future__ import annotations

from .. import arbitration
from ...notifications import PushError
from ...tasks import (
    DEFAULT_CUT_IN_KEYS, INTERNAL_TASK_KEYS, find_task, strip_retired_options,
    validate_task_options, validate_task_times
)
from ..completions import completion_is_settled, retry_delay_minutes
from ..models import QueueItem, ScheduleRule, new_id, validate_schedule_retry_settings
from ..scheduler import ScheduleDeferred, parse_iso_dt
from ..worker import serialized_lifecycle
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from typing import Any
import json
from .common import QueueEditConflict, _known_task, logger


class ScheduleService:
    def _schedule_retries_used_locked(self, entry: dict[str, Any]) -> int:
        return max(self._schedule_retry_counts.get(entry['occurrence_id'], 0), entry['schedule_retry_attempt'])

    def _retry_preset_signature_locked(self, rule: ScheduleRule) -> str | None:
        if rule.target_type == 'task':
            return ''
        preset = self._presets.get(rule.target_key)
        if preset is None:
            return None
        policy = (preset.on_no_stamina, preset.on_task_failed, preset.max_stamina_budget)
        params = (preset.items, preset.rounds, preset.rest)
        if any(value is not None for value in policy):
            params = (*params, policy)
        params = json.dumps(params, sort_keys=True)
        return sha256(params.encode('utf-8')).hexdigest()

    def _retry_refusal_locked(
        self, entry: dict[str, Any], rule: ScheduleRule | None, retry: dict[str, Any],
    ) -> str:
        if rule is None:
            return '规则已删除'
        if not rule.enabled:
            return '规则已停用'
        if rule.device_id != entry['device_id'] or rule.retry_revision != retry['revision']:
            return '规则的目标、参数或重试设置已变更'
        signature = self._retry_preset_signature_locked(rule)
        if signature is None or signature != retry['preset_signature']:
            return '方案已移除或参数已变更'
        device = self._devices.get(rule.device_id)
        if device is None or not device.enabled:
            return '设备已禁用或移除'
        if device.safe_mode:
            return '设备处于安全模式'
        account = entry.get('account_id', '')
        if (account and account not in device.accounts) or (device.accounts and not account):
            return '原任务的账号绑定已变更'
        if device.id in self._manual_holds:
            return '设备待手动处理'
        source = next((item for item in self._queues.get(device.id, ()) if item.id == entry['queue_item_id']
                       and item.attempt_id == entry['attempt_id'] and item.schedule_id == rule.id
                       and item.status == 'failed'), None)
        if source is None:
            return '失败的队列项已移除或手动重跑'
        if ((source.task, source.times) != (entry['task'], entry['times'])
                or source.options != strip_retired_options(source.task, entry['options'])):
            return '失败队列项的参数已变更'
        if self._schedule_retries_used_locked(entry) >= rule.retry_limit:
            return f'已用完 {rule.retry_limit} 次重试'
        try:
            normal_at = parse_iso_dt(rule.next_run_at)
            if normal_at and normal_at.timestamp() < datetime.fromisoformat(retry['next_at']).timestamp():
                return '下一次正常触发早于重试时间'
        except (ValueError, OverflowError, OSError):
            return '规则的下次时间无效'
        return ''

    def _log_schedule_retry(self, entry: dict[str, Any], message: str, *, abandoned: bool = False) -> None:
        self.log_store.append(
            entry['device_id'], level='WARNING' if abandoned else 'INFO', logger_name=__name__, kind='step',
            event='schedule.retry_abandoned' if abandoned else 'schedule.retry', task=entry['task_name'],
            message=f'定时任务「{entry["task_name"]}」{message}',
        )

    def _prepare_schedule_retry_locked(
        self, completion: dict[str, Any], failed_at_iso: str,
    ) -> tuple[str, bool] | None:
        failed_at = datetime.fromisoformat(failed_at_iso)
        entry = completion['entry']
        rule = self.scheduler.get_rule(entry['schedule_id'])
        if rule is None or not rule.retry_limit:
            return None
        used = self._schedule_retries_used_locked(entry)
        # Waiting failures reserve slots without counting as delivered retries for backoff.
        reserved = sum(1 for row in self._completions.values()
                       if row.get('retry') and row['entry']['occurrence_id'] == entry['occurrence_id'])
        if used < rule.retry_limit <= used + reserved:
            return f'放弃重试（本次触发的 {rule.retry_limit} 次重试已有安排）', True
        delay = retry_delay_minutes(rule.retry_delay_minutes, used)
        try:
            next_at = datetime.fromtimestamp(failed_at.timestamp() + delay * 60, failed_at.tzinfo)
        except (ValueError, OverflowError, OSError):
            return '放弃重试（失败时间无效）', True
        retry = {
            'next_at': next_at.isoformat(),
            'revision': rule.retry_revision,
            'preset_signature': self._retry_preset_signature_locked(rule),
        }
        if reason := self._retry_refusal_locked(entry, rule, retry):
            return f'放弃重试（{reason}）', True
        completion['retry'] = retry
        return f'失败，将在 {delay} 分钟后重试（第 {used + reserved + 1}/{rule.retry_limit} 次）', False

    def _abandon_schedule_retry_locked(self, key: str, completion: dict[str, Any], reason: str) -> None:
        completion.pop('retry')
        if completion_is_settled(completion):
            del self._completions[key]
        self._completion_dirty = True
        self._log_schedule_retry(completion['entry'], f'放弃重试（{reason}）', abandoned=True)

    def _prune_schedule_retries_locked(self) -> bool:
        changed = False
        for key, completion in list(self._completions.items()):
            if retry := completion.get('retry'):
                entry = completion['entry']
                rule = self.scheduler.get_rule(entry['schedule_id'])
                if reason := self._retry_refusal_locked(entry, rule, retry):
                    self._abandon_schedule_retry_locked(key, completion, reason)
                    changed = True
        return changed

    def _poll_schedules(self) -> None:
        now = self._clock().timestamp()
        self.runtime_limits.heartbeat()
        windows = {}
        for rule in self.scheduler.list_state()['rules']:
            if not (rule['enabled'] and rule['auto_start'] and rule['priority'] == 1 and rule['next_run_at']):
                continue
            stamp = rule['next_run_at']
            due = datetime.fromisoformat(stamp).timestamp()
            if due - rule['drain_minutes'] * 60 <= now <= due:
                windows.setdefault(rule['device_id'], []).append((due, f"{rule['id']}@{stamp}"))
        with self._lock:
            probes = []
            held = self._maintenance_devices()
            for key, queue in list(self._queues.items()):
                if key in held or key in self._manual_holds or key not in self._devices:
                    continue
                self._expire_windows_locked(key, now)
                for item in queue:
                    if item.status == 'pending' and item.priority == 1 and item.occurrence_id:
                        windows.setdefault(key, []).append((now, item.occurrence_id))
                self.pool.get(key).request_soft_drain(min(windows.get(key, [(0, '')]))[1])
                if any(q.status == 'pending' and (q.drained_for and not self._drain_blocked(q) or
                       0 < q.runtime_hold_until <= now) for q in queue):
                    if self._devices[key].enabled:
                        probes.append(key)
            for key in held:
                if self._closed or key in self._manual_holds or not self._devices[key].enabled:
                    continue
                wait = next(q for q in self._queues[key] if q.status == 'maintenance_wait')
                if ((wait.game_maintenance or {}).get('auto_resume') is not False
                        and self._probe_due(wait, now) and now >= self._probe_dispatch.get(key, 0)):
                    # Also bound attempts when a different process already holds the device lease.
                    self._probe_dispatch[key] = now + 120
                    probes.append(key)
        for key in probes:
            self.pool.get(key).start()
        self._drain_completions()
        self.cloud_sync.poll()
        self.pool.power.poll(self._configured_devices, lambda key: self.pool.all_snapshots().get(key, {}).get('state'))
        try:
            self._send_daily_digests()
        except (OSError, ValueError, PushError):
            logger.warning('未生成资源日报', exc_info=True)
        now = self._clock().timestamp()
        with self._lock:
            held = self._maintenance_devices()
            due = sorted(
                ((datetime.fromisoformat(retry['next_at']).timestamp(), key)
                 for key, completion in self._completions.items() if (retry := completion.get('retry'))
                 and completion['entry'].get('device_id') not in held),
                key=lambda candidate: candidate[0],
            )
        for next_at, key in due:
            if next_at > now:
                break
            self._enqueue_schedule_retry(key)

    @serialized_lifecycle
    def _enqueue_schedule_retry(self, key: str) -> None:
        with self._lock:
            completion = self._completions.get(key)
            if completion is None or not (retry := completion.get('retry')):
                return
            entry = completion['entry']
            rule = self.scheduler.get_rule(entry['schedule_id'])
            if reason := self._retry_refusal_locked(entry, rule, retry):
                self._abandon_schedule_retry_locked(key, completion, reason)
                self._save_completion_progress_locked()
                self._publish_schedules()
                return
            device_id = rule.device_id
            try:
                spec = find_task(entry['task'])
                times = entry['times']
                validate_task_times(spec.key, times)
                options = strip_retired_options(spec.key, entry['options'])
                rest = options.pop('rest_s', None)
                options = validate_task_options(spec.key, options)
                if type(rest) is int and rest > 0:
                    options['rest_s'] = rest
            except (TypeError, ValueError, AttributeError) as exc:
                self._abandon_schedule_retry_locked(key, completion, f'任务参数无效：{exc}')
                self._save_completion_progress_locked()
                self._publish_schedules()
                return
            occurrence_id = entry['occurrence_id']
            item = self._make_item(spec, times, options, rule.id, occurrence_id)
            item.account_id = entry.get('account_id', '')
            item.schedule_retry_attempt = self._schedule_retries_used_locked(entry) + 1
            item.cut_in = rule.cut_in
            # Retire the wait in the same queue snapshot that adds the new item.
            completion.pop('retry')
            if completion_is_settled(completion):
                del self._completions[key]
            previous_counts = self._schedule_retry_counts
            self._schedule_retry_counts = {**previous_counts, occurrence_id: item.schedule_retry_attempt}
            try:
                added, = self._commit_items(device_id, [item], {}, occurrence_id='',
                                            front=rule.cut_in or self._is_looping(device_id))
            except BaseException as exc:
                self._schedule_retry_counts = previous_counts
                completion['retry'] = retry
                self._completions[key] = completion
                if not isinstance(exc, OSError):
                    raise
                self._report_completion_save_failure()
                return
            self._publish_schedules()
        try:
            if rule.cut_in and rule.target_type == 'task':
                self._interrupt_with_queued_item(device_id, added)
            if rule.auto_start:
                self.start_device(device_id)
        except Exception as exc:
            self._log_schedule_retry(entry, f'已重新入队，自动开始失败（{exc}）')

    def _drop_rules_of_removed_tasks(self) -> None:
        """Remove obsolete schedule targets, strip retired options, and sync preset rule names."""
        for rule in self.scheduler.list_state()['rules']:
            if rule['target_type'] == 'preset':
                with self._lock:
                    preset = self._presets.get(rule['target_key'])
                if preset is not None:
                    self.scheduler.sync_preset_rule_names(preset.id, preset.name)
                continue
            if rule['target_type'] != 'task':
                continue
            if not _known_task(rule['target_key']):
                logger.warning('删除指向已移除任务的定时计划: %s (%s)', rule['name'], rule['target_key'])
                self.scheduler.delete_rule(rule['id'])
                continue
            options = rule.get('options')
            if isinstance(options, dict) and (kept := strip_retired_options(rule['target_key'], options)) != options:
                logger.warning('定时计划「%s」移除已下线的任务选项', rule['name'])
                self.scheduler.replace_rule_options(rule['id'], kept)

    def _occurrence_delivered(self, occurrence_id: str) -> bool:
        with self._lock:
            return any(item.occurrence_id == occurrence_id
                       for queue in self._queues.values() for item in queue)

    def _cut_in(self, device_id: str, entry: dict[str, Any], *, schedule_id: str, occurrence_id: str) -> None:
        """Put one task ahead of everything waiting and, if a task is running, run it inside that run."""
        added = self.enqueue_batch(device_id, [entry], schedule_id=schedule_id,
                                   occurrence_id=occurrence_id, front=True, cut_in=True)
        if added:
            self._interrupt_with_queued_item(device_id, added[0])

    def _interrupt_with_queued_item(self, device_id: str, expected: dict[str, Any]) -> None:
        try:
            worker = self.pool.get(device_id)
        except KeyError:
            return
        # A cut-in shares the active login, configuration and journal directory.
        if self._ensure_device(device_id).accounts or expected.get('account_id'):
            active = worker.status_snapshot().get('current_item') or {}
            if not expected.get('account_id') or active.get('account_id') != expected['account_id']:
                return
        worker.interrupt(expected['task'], lambda run_id: self._claim_pending(device_id, expected, run_id=run_id),
                         times=expected['times'], options=expected['options'])

    def _handle_schedule_trigger(self, rule: ScheduleRule, occurrence_id: str = '') -> None:
        if rule.device_id in self._maintenance_devices():
            raise ScheduleDeferred
        # While the queue loops it never runs dry, so an ordinary scheduled task would wait a
        # whole cycle at the end: put it next instead. Scheduled tasks never join the loop.
        looping = self._is_looping(rule.device_id)
        if rule.cut_in and rule.target_type == 'preset':
            # A preset is several tasks: it goes to the front of the queue as a block.
            self.apply_preset(rule.device_id, rule.target_key, occurrence_id=occurrence_id, front=True,
                              schedule_id=rule.id, cut_in=True, account_id=rule.account_id)
        elif rule.cut_in:
            self._cut_in(rule.device_id, {'task': rule.target_key, 'times': rule.times, 'options': rule.options, 'account_id': rule.account_id},
                         schedule_id=rule.id, occurrence_id=occurrence_id)
        elif rule.target_type == 'preset':
            self.apply_preset(rule.device_id, rule.target_key, occurrence_id=occurrence_id, front=looping,
                              schedule_id=rule.id, account_id=rule.account_id)
        else:
            self.enqueue(
                rule.device_id,
                task=rule.target_key,
                times=rule.times,
                options=rule.options, account_id=rule.account_id,
                schedule_id=rule.id,
                occurrence_id=occurrence_id,
                front=looping,
            )
        if rule.auto_start:
            self.start_device(rule.device_id)

    def _claim_pending(self, device_id: str, expected: dict[str, Any], *, run_id: str) -> QueueItem | None:
        """Take one specific waiting item out of the queue order (it is about to run as a cut-in)."""
        with self._lock:
            if device_id in self._manual_holds:
                return None
            queue = self._queues.get(device_id, [])
            for index, item in enumerate(queue):
                if item.id == expected['id'] and item.status == 'pending' and item.not_before <= self._clock().timestamp():
                    if item.deadline_at and datetime.fromisoformat(item.deadline_at).timestamp() <= self._clock().timestamp():
                        return None
                    if (item.task, item.times, item.options) != (expected['task'], expected['times'], expected['options']):
                        return None
                    for host_index, host in enumerate(queue):
                        if host.run_id == run_id and host.status in ('running', 'paused'):
                            if host.account_id != item.account_id:
                                return None
                            # Publish both changes together so the device only has one running item.
                            queue[host_index] = replace(host, status='paused')
                            try:
                                return self._claim_item_locked(device_id, index, run_id=run_id)
                            except BaseException:
                                queue[host_index] = host
                                raise
                    return None
        return None

    def _schedule_retry_states_locked(self) -> dict[str, dict[str, Any]]:
        states: dict[str, dict[str, Any]] = {}
        for completion in self._completions.values():
            if not (retry := completion.get('retry')):
                continue
            entry = completion['entry']
            rule = self.scheduler.get_rule(entry['schedule_id'])
            if self._retry_refusal_locked(entry, rule, retry):
                continue
            current = states.get(rule.id)
            if current is None or datetime.fromisoformat(retry['next_at']) < datetime.fromisoformat(current['next_at']):
                states[rule.id] = {
                    'attempt': self._schedule_retries_used_locked(entry) + 1,
                    'limit': rule.retry_limit,
                    'next_at': retry['next_at'],
                }
        return states

    def list_schedules(self) -> dict[str, Any]:
        with self._lock:
            state = self.scheduler.list_state()
            if conflicts := arbitration.conflicts(state['rules']):
                state['conflicts'] = conflicts
            retries = self._schedule_retry_states_locked()
            for rule in state['rules']:
                rule['retry'] = retries.get(rule['id'])
            return state

    def _publish_schedules(self) -> None:
        self.broadcaster.publish({'type': 'schedules_updated', 'schedules': self.list_schedules()})

    def _refresh_schedule_retries_locked(self) -> None:
        if self._prune_schedule_retries_locked():
            self._save_completion_progress_locked()
            self._publish_schedules()

    def _check_operator_schedule(self, rule):
        if rule.target_type == 'preset':
            preset = self._presets[rule.target_key]
            return self._check_operator_entries(rule.device_id, preset.items, account_id=rule.account_id,
                                                on_no_stamina=preset.on_no_stamina)
        else:
            entries = [dict(task=find_task(rule.target_key).key, times=rule.times,
                            options=rule.options, account_id=rule.account_id)]
        self._check_operator_entries(rule.device_id, entries)

    def upsert_schedule(self, payload: dict[str, Any], *, operator: bool = False) -> dict[str, Any]:
        for name in ('enabled', 'auto_start', 'cut_in'):
            if name in payload and type(payload[name]) is not bool:
                raise ValueError(f'{name} must be boolean')
        if 'jitter_minutes' in payload and (type(payload['jitter_minutes']) is not int
                                            or not 0 <= payload['jitter_minutes'] <= 60):
            raise ValueError('随机推迟须为 0..60 分钟的整数')
        validate_task_times('', payload.get('times'))
        rule_id = str(payload.get('id') or '').strip() or new_id('sched')
        use_cut_in_default = 'cut_in' not in payload
        with self._lock:
            self._ensure_device(str(payload.get('device_id') or ''))
            previous = self.scheduler.get_rule(rule_id)
            limit = payload.get('retry_limit', previous.retry_limit if previous else 0)
            delay = payload.get('retry_delay_minutes', previous.retry_delay_minutes if previous else 5)
            validate_schedule_retry_settings(limit, delay)
            timing = {key: getattr(previous, key) for key in ('timezone', 'active_start', 'active_end', 'priority',
                      'window_end_hhmm', 'deadline_minutes', 'drain_minutes', 'jitter_minutes')} if previous else {}
            rule = ScheduleRule.from_dict({**timing, **payload, 'id': rule_id, 'options': {},
                                           'retry_limit': limit, 'retry_delay_minutes': delay})
            if rule.target_type == 'preset':
                validate_task_options('', payload.get('options'))
                if rule.target_key not in self._presets:
                    raise ValueError(f'未知预设: {rule.target_key}')
                default_account = payload.get('account_id', previous.account_id if previous else '')
                entries = self._presets[rule.target_key].items
                if default_account or any(not entry.get('account_id') for entry in entries):
                    rule.account_id = self._account_for(rule.device_id, default_account)
                for entry in entries:
                    self._account_for(rule.device_id, entry.get('account_id') or rule.account_id)
                default_cut_in = False
            else:
                rule.account_id = self._account_for(rule.device_id, payload.get('account_id', previous.account_id if previous else ''))
                spec = find_task(rule.target_key)
                if spec.key in INTERNAL_TASK_KEYS:
                    raise ValueError(f'「{spec.name}」请在设置中执行，不能设为定时计划')
                validate_task_times(spec.key, rule.times)
                rule.options = validate_task_options(spec.key, payload.get('options'))
                default_cut_in = spec.key in DEFAULT_CUT_IN_KEYS
            if operator:
                self._check_operator_schedule(rule)
            saved = self.scheduler.upsert_rule(rule, default_cut_in=default_cut_in if use_cut_in_default else None)
            self._refresh_schedule_retries_locked()
            return {**saved.to_dict(), 'retry': self._schedule_retry_states_locked().get(rule_id)}

    def set_schedule_enabled(self, rule_id: str, enabled: bool, *, operator: bool = False) -> dict[str, Any]:
        with self._lock:
            if operator and enabled and (rule := self.scheduler.get_rule(rule_id)):
                self._check_operator_schedule(rule)
            saved = self.scheduler.set_rule_enabled(rule_id, enabled)
            self._refresh_schedule_retries_locked()
            return {**saved, 'retry': self._schedule_retry_states_locked().get(rule_id)}

    def configure_guild_week(self, payload: dict[str, Any]) -> dict[str, Any]:
        from ..guild_calendar import guild_week

        timing = {'boss_at', 'feast_at', 'feast_weekdays', 'raid_at', 'daily_at'}
        if (not isinstance(payload, dict) or not timing <= payload.keys()
                or payload.keys() - (timing | {'device_id', 'account_id', 'apply', 'block_minutes', 'kirin_at'})
                or not isinstance(payload.get('device_id'), str) or type(payload.get('apply', False)) is not bool):
            raise ValueError('寮周历参数无效')
        with self._lock:
            device_id = payload['device_id']
            account = self._account_for(device_id, payload.get('account_id', ''))
            rules = guild_week(device_id, account, kirin_at=payload.get('kirin_at', '19:00'),
                               block_minutes=payload.get('block_minutes', 60),
                               **{name: payload[name] for name in timing})
            if not payload.get('apply', False):
                return {'rules': [rule.to_dict() for rule in rules], 'applied': False}
            result = self.scheduler.install_calendar(rules)
            self._refresh_schedule_retries_locked()
        self._publish_schedules()
        return {'rules': result, 'applied': True}

    def run_schedule_now(self, rule_id, next_run_at, *, operator=False):
        with self._lock:
            rule = self.scheduler.get_rule(rule_id)
            if not rule or not rule.enabled or not rule.next_run_at or rule.next_run_at != next_run_at:
                raise QueueEditConflict('定时计划已变化，请刷新倒计时。')
            if operator:
                self._check_operator_schedule(rule)
        self.scheduler.fire_now(rule)

    def delete_schedule(self, rule_id: str) -> None:
        with self._lock:
            self.scheduler.delete_rule(rule_id)
            self._refresh_schedule_retries_locked()

    def clear_missed_schedules(self) -> None:
        self.scheduler.clear_missed()
