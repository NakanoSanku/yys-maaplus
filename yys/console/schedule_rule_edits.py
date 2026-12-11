"""Edits to persisted scheduler rules and countdown renewals."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
import math
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from ..tasks import DEFAULT_CUT_IN_KEYS
from . import arbitration, scheduler as scheduler_bindings
from .models import QueueItem, ScheduleRule, validate_schedule_retry_settings
from .plans import remaining_count


class ScheduleRuleEdits:
    if TYPE_CHECKING:
        from threading import RLock

        _lock: RLock
        _rules: dict[str, ScheduleRule]
        _custom_clock: bool

        def _now(self) -> datetime: ...

        def _save_locked(self) -> None: ...

        def _scheduled_activation(self, rule: ScheduleRule, target: datetime) -> datetime: ...

    def _set_next_rule_run(self, rule: ScheduleRule) -> None:
        if rule.enabled:
            now = self._now()
            nxt = scheduler_bindings.compute_next_run(rule, now, tz=now.tzinfo if self._custom_clock else 'local')
            if rule.kind == 'once' and nxt is None and not scheduler_bindings.is_countdown_rule(rule):
                raise ValueError('单次计划时间必须晚于当前时间')
            rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''
        else:
            rule.next_run_at = ''

    @staticmethod
    def validate_rule(rule: ScheduleRule) -> None:
        arbitration.validate(rule.priority, rule.window_end_hhmm, rule.deadline_minutes, rule.drain_minutes)
        if rule.kind not in ('daily', 'interval', 'once') or rule.target_type not in ('task', 'preset'):
            raise ValueError('计划类型或执行目标类型无效')
        if (type(rule.interval_minutes) is not int or rule.interval_minutes < 1 or not rule.weekdays
                or any(type(day) is not int or day not in range(7) for day in rule.weekdays)):
            raise ValueError('计划间隔或执行星期无效')
        validate_schedule_retry_settings(rule.retry_limit, rule.retry_delay_minutes)
        scheduler_bindings._parse_hhmm(rule.time_hhmm)
        if rule.timezone not in ('local', 'Asia/Shanghai'):
            raise ValueError('计划时区须为本机或北京时间')
        if rule.active_start or rule.active_end:
            if scheduler_bindings._parse_hhmm(rule.active_start) == scheduler_bindings._parse_hhmm(rule.active_end):
                raise ValueError('可执行时段的开始和结束时间须不同')

    def prepare_imported_rule(self, rule: ScheduleRule) -> ScheduleRule:
        """Recompute local timing without carrying over executions, misses or retry identity."""
        self.validate_rule(rule)
        now = self._now()
        nxt = scheduler_bindings.compute_next_run(replace(rule, enabled=True), now, tz=now.tzinfo if self._custom_clock else 'local')
        if rule.kind == 'once' and nxt is None:
            rule.enabled = False
        rule.next_run_at = nxt.isoformat(timespec='seconds') if rule.enabled and nxt else ''
        rule.retry_revision = uuid4().hex
        return rule

    def upsert_rule(self, rule: ScheduleRule, *, default_cut_in: bool | None = None) -> ScheduleRule:
        self.validate_rule(rule)
        with self._lock:
            previous = self._rules.get(rule.id)
            if default_cut_in is not None:
                cut_in = default_cut_in
                if previous is not None and (previous.target_type, previous.target_key) == (rule.target_type, rule.target_key):
                    cut_in = previous.cut_in
                rule = replace(rule, cut_in=cut_in)
            if previous is not None and scheduler_bindings._same_schedule_timing(previous, rule):
                rule = replace(rule, next_run_at=previous.next_run_at, last_run_at=previous.last_run_at,
                               missed_at=previous.missed_at, missed_reason=previous.missed_reason,
                               last_error=previous.last_error)
            else:
                self._set_next_rule_run(rule)
            retry_inputs = ('enabled', 'device_id', 'account_id', 'target_type', 'target_key', 'times', 'options',
                            'retry_limit', 'retry_delay_minutes')
            if previous is None or any(getattr(previous, key) != getattr(rule, key) for key in retry_inputs):
                rule.retry_revision = uuid4().hex
            else:
                rule.retry_revision = previous.retry_revision
            self._rules[rule.id] = rule
            try:
                self._save_locked()
            except OSError:
                if previous is None:
                    del self._rules[rule.id]
                else:
                    self._rules[rule.id] = previous
                raise
        return rule

    def replace_rule_options(self, rule_id: str, options: dict[str, Any]) -> None:
        """Rewrite a rule's saved task options without moving its next run."""
        with self._lock:
            previous = self._rules[rule_id]
            self._rules[rule_id] = replace(previous, options=dict(options), retry_revision=uuid4().hex)
            try:
                self._save_locked()
            except OSError:
                self._rules[rule_id] = previous
                raise

    def install_calendar(self, rules):
        with self._lock:
            previous = self._rules.copy()
            try:
                for rule in rules:
                    self.validate_rule(rule)
                    old = previous.get(rule.id)
                    if old is not None and scheduler_bindings._same_schedule_timing(old, rule):
                        rule = replace(rule, next_run_at=old.next_run_at, last_run_at=old.last_run_at)
                    else:
                        self._set_next_rule_run(rule)
                    rule.retry_revision = uuid4().hex
                    self._rules[rule.id] = rule
                self._save_locked()
            except BaseException:
                self._rules = previous
                raise
            return [self._rules[rule.id].to_dict() for rule in rules]

    def reschedule_from_countdown(self, device_id: str, item: QueueItem, due: float) -> bool:
        now = self._now()
        if not 0 < due - now.timestamp() <= 100 * 3600:
            return False
        when = datetime.fromtimestamp(math.ceil(due), timezone.utc).astimezone(
            now.tzinfo if self._custom_clock else None,
        )
        next_run = when.isoformat(timespec='seconds')
        renewal_id = scheduler_bindings._countdown_rule_id(device_id, item.task, item.account_id)

        def same_task(rule: ScheduleRule) -> bool:
            return (rule.device_id == device_id and rule.target_type == 'task' and rule.account_id == item.account_id
                    and rule.target_key in (item.task, item.task_name))

        with self._lock:
            source = self._rules.get(item.schedule_id)
            if item.schedule_id and source is None:
                return False  # The plan was removed while its task ran.
            previous = self._rules.get(renewal_id)
            if source and same_task(source) and source.kind != 'once':
                previous = source
            elif previous is None:
                recurring = ((run_at, rule) for rule in self._rules.values()
                             if same_task(rule) and rule.enabled and rule.kind != 'once'
                             and (run_at := scheduler_bindings.parse_iso_dt(rule.next_run_at)) is not None)
                earliest = min(recurring, key=lambda row: row[0].timestamp(), default=None)
                previous = earliest[1] if earliest is not None else None
            if previous is not None:
                if not same_task(previous) or not previous.enabled:
                    return False
                when = self._scheduled_activation(previous, when)
                next_run = when.isoformat(timespec='seconds')
                details = (item.result or {}).get('details') or {}
                if (item.task == 'guild' and previous.kind == 'interval'
                        and details.get('guild_renewal') in ('cooldown', 'cooldown_unread')):
                    scheduled = scheduler_bindings.parse_iso_dt(previous.next_run_at, default_tz=now.tzinfo)
                    # Recovery is the earliest valid time. Keep a later interval occurrence.
                    if scheduled is not None and scheduled.timestamp() >= when.timestamp():
                        return False
                updated = replace(previous, next_run_at=next_run,
                                  run_at=next_run if previous.kind == 'once' else previous.run_at)
                if updated == previous:
                    return False
            else:
                guild = item.task == 'guild'
                if guild and any(same_task(rule) and not rule.enabled and rule.kind != 'once'
                                 for rule in self._rules.values()):
                    return False
                name_suffix = '自动续排' if guild else '按倒计时'
                updated = ScheduleRule(
                    id=renewal_id, name=f'{item.task_name or item.task} · {name_suffix}', device_id=device_id,
                    kind='once', run_at=next_run, next_run_at=next_run, target_key=item.task, account_id=item.account_id,
                    times=(remaining_count(item) if item.task == 'personal' else item.times if guild else None),
                    options={key: value for key, value in item.options.items() if key != 'rest_s'},
                    auto_start=source.auto_start if source else True,
                    cut_in=source.cut_in if source and same_task(source) else (
                        item.task in DEFAULT_CUT_IN_KEYS or guild),
                )
            self._rules[updated.id] = updated
            try:
                self._save_locked()
            except OSError:
                if previous is None:
                    del self._rules[updated.id]
                else:
                    self._rules[updated.id] = previous
                raise
        return True

    def sync_preset_rule_names(self, preset_id: str, new_name: str, *, old_name: str = '') -> bool:
        """Keep auto-generated names of schedule rules targeting `preset_id` synced with its name."""
        changed = False
        with self._lock:
            for rule_id, rule in list(self._rules.items()):
                if rule.target_type != 'preset' or rule.target_key != preset_id:
                    continue
                prefix = scheduler_bindings._auto_schedule_prefix(rule)
                expected = f'{prefix}{new_name}'
                if rule.name == expected:
                    continue
                if rule.name.startswith(prefix) or (old_name and rule.name == old_name):
                    self._rules[rule_id] = replace(rule, name=expected)
                    changed = True
            if changed:
                self._save_locked()
        return changed

    def set_rule_enabled(self, rule_id: str, enabled: bool) -> dict[str, Any]:
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self._lock:
            previous = self._rules.get(rule_id)
            if previous is None:
                raise KeyError(f'Unknown schedule: {rule_id}')
            if previous.enabled == enabled:
                return previous.to_dict()
            updated = replace(previous, enabled=enabled, retry_revision=uuid4().hex)
            self._set_next_rule_run(updated)
            self._rules[rule_id] = updated
            try:
                self._save_locked()
            except BaseException:
                self._rules[rule_id] = previous
                raise
            return updated.to_dict()

    def delete_rule(self, rule_id: str) -> None:
        with self._lock:
            if rule_id not in self._rules:
                raise KeyError(f'Unknown schedule: {rule_id}')
            previous = self._rules.copy()
            self._rules.pop(rule_id)
            try:
                self._save_locked()
            except OSError:
                self._rules = previous
                raise

    def delete_rules_for_device(self, device_id: str) -> bool:
        """Drop every rule of a removed device; its occurrences could never be delivered."""
        with self._lock:
            kept = {key: rule for key, rule in self._rules.items() if rule.device_id != device_id}
            if len(kept) == len(self._rules):
                return False
            previous, self._rules = self._rules, kept
            try:
                self._save_locked()
            except BaseException:
                self._rules = previous
                raise
        return True
