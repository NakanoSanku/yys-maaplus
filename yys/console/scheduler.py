"""Scheduling engine: daily/interval/once rules and DST-safe computation."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, time as dt_time, timedelta, timezone
from pathlib import Path
import logging
import math
import threading
from typing import Any, Callable
from uuid import uuid4

from ..tasks import DEFAULT_CUT_IN_KEYS
from .logs import EventBroadcaster
from .models import QueueItem, ScheduleRule, now_dt, read_json, validate_schedule_retry_settings, write_json

logger = logging.getLogger(__name__)
UNDELIVERED_REASON = '计划已到点，但加入队列前控制台中断；没有自动补跑'
MAX_MISSED_EVENTS = 200  # the notices are shown until the user clears them


def parse_iso_dt(value: str, *, default_tz: Any = None) -> datetime | None:
    text = str(value or '').strip()
    if not text:
        return None
    normalized = text[:-1] + '+00:00' if text.endswith('Z') else text
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        if default_tz == 'local':
            return parsed.astimezone()
        tz = default_tz or now_dt().tzinfo
        parsed = parsed.replace(tzinfo=tz)
    return parsed


def _parse_hhmm(value: str) -> tuple[int, int]:
    parts = str(value or '').strip().split(':')
    if len(parts) != 2:
        raise ValueError(f'时间格式必须为 HH:MM: {value!r}')
    hour = int(parts[0])
    minute = int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f'时间超出范围 HH:MM: {value!r}')
    return hour, minute


def _auto_schedule_prefix(rule: ScheduleRule) -> str:
    if rule.kind == 'daily':
        return f'{rule.time_hhmm} '
    if rule.kind == 'interval':
        return f'每{rule.interval_minutes}分 '
    return '单次 '


def _countdown_rule_id(device_id: str, task: str) -> str:
    return f'renewal-{device_id}-{task}'


def is_countdown_rule(rule: ScheduleRule) -> bool:
    return (rule.kind == 'once' and rule.target_type == 'task'
            and rule.id == _countdown_rule_id(rule.device_id, rule.target_key))


def same_instant(left: str, right: str) -> bool:
    a, b = parse_iso_dt(left), parse_iso_dt(right)
    return a is not None and b is not None and a.timestamp() == b.timestamp()


def _same_schedule_timing(previous: ScheduleRule, updated: ScheduleRule) -> bool:
    if (previous.kind == updated.kind == 'once' and previous.enabled and updated.enabled
            and previous.last_run_at and not previous.next_run_at):
        # A consumed one-off may still be enabled for retries. Editing its target must not rearm it.
        return previous.run_at == updated.run_at or same_instant(previous.run_at, updated.run_at)
    if (previous.enabled, previous.device_id, previous.target_type, previous.target_key, previous.kind) != (
        updated.enabled, updated.device_id, updated.target_type, updated.target_key, updated.kind,
    ):
        return False
    if updated.kind == 'daily':
        return previous.time_hhmm == updated.time_hhmm and set(previous.weekdays) == set(updated.weekdays)
    if updated.kind == 'interval':
        return previous.interval_minutes == updated.interval_minutes
    return previous.run_at == updated.run_at or same_instant(previous.run_at, updated.run_at)


def _resolve_wall_time(local_date: Any, target_time: dt_time, tz: Any) -> datetime:
    """Resolve naive date + wall time in `tz`, handling DST spring-forward/fall-back safely."""
    wall = datetime.combine(local_date, target_time)
    if tz == 'local':
        return wall.astimezone()
    first = wall.replace(tzinfo=tz, fold=0)
    roundtrip = first.astimezone(timezone.utc).astimezone(tz)
    if roundtrip.replace(tzinfo=None) != wall:
        # Non-existent spring-forward hour: shift cleanly past the gap into valid local time.
        return roundtrip
    return first


def compute_next_run(
    rule: ScheduleRule,
    after: datetime,
    *,
    tz: Any = None,
) -> datetime | None:
    """Compute next occurrence strictly after `after` (timezone-aware), DST-safe."""
    if not rule.enabled:
        return None
    system_local = tz == 'local'
    target_tz = after.astimezone().tzinfo if system_local else (tz or after.tzinfo or now_dt().tzinfo)
    after_local = after.astimezone(target_tz) if after.tzinfo else after.replace(tzinfo=target_tz)
    after_utc = after_local.astimezone(timezone.utc)

    if rule.kind == 'once':
        target = parse_iso_dt(rule.run_at, default_tz='local' if system_local else target_tz)
        if target is None:
            raise ValueError('单次计划必须指定 run_at 时间')
        if target.astimezone(timezone.utc) <= after_utc:
            return None
        return target.astimezone(None if system_local else target_tz)

    if rule.kind == 'interval':
        minutes = int(rule.interval_minutes)
        if minutes < 1:
            raise ValueError('interval_minutes 必须 >= 1')
        next_utc = after_utc + timedelta(minutes=minutes)
        return next_utc.astimezone(None if system_local else target_tz)

    if rule.kind == 'daily':
        hour, minute = _parse_hhmm(rule.time_hhmm)
        weekdays = set(rule.weekdays)
        if not weekdays or any(type(day) is not int or day not in range(7) for day in weekdays):
            raise ValueError('至少选择一个执行星期')
        target_time = dt_time(hour, minute)
        base_date = after_local.date()
        for offset in range(0, 8):
            cand_date = base_date + timedelta(days=offset)
            if cand_date.weekday() not in weekdays:
                continue
            cand = _resolve_wall_time(cand_date, target_time, 'local' if system_local else target_tz)
            if cand.astimezone(timezone.utc) > after_utc:
                return cand
        return None

    raise ValueError(f'未知计划类型: {rule.kind}')


class ScheduleManager:
    """Manages persisted cron/interval/once rules and missed notices."""

    def __init__(
        self,
        workspace_dir: Path,
        *,
        broadcaster: EventBroadcaster,
        on_trigger: Callable[[ScheduleRule, str], None],
        clock: Callable[[], datetime] | None = None,
        is_delivered: Callable[[str], bool] | None = None,
        on_poll: Callable[[], None] | None = None,
    ) -> None:
        self._workspace_dir = workspace_dir
        self._path = workspace_dir / '.maaplus/console/schedules.json'
        self._broadcaster = broadcaster
        self._on_trigger = on_trigger
        self._clock = clock or now_dt
        self._custom_clock = clock is not None
        self._is_delivered = is_delivered or (lambda _occurrence_id: False)
        self._on_poll = on_poll
        # Outbox: occurrences recorded as fired (same atomic write) but not yet handed to the queue.
        self._pending: list[dict[str, Any]] = []
        self._last_loop_error = ''
        self._last_poll_error = ''

        self._lock = threading.RLock()
        self._tick_lock = threading.Lock()
        self._rules: dict[str, ScheduleRule] = {}
        self._missed_events: list[dict[str, Any]] = []
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self._load_and_check_missed()

    def _now(self) -> datetime:
        current = self._clock()
        if current.tzinfo is None:
            return current.replace(tzinfo=now_dt().tzinfo)
        return current

    def _save_locked(self) -> None:
        del self._missed_events[:-MAX_MISSED_EVENTS]
        write_json(self._path, self.rules_payload(self._rules))

    @contextmanager
    def locked_rules(self):
        with self._lock:
            yield self._rules

    def suspend_polling(self):
        # Import must wait for a complete tick, including its queue hand-off.
        return self._tick_lock

    @property
    def path(self) -> Path:
        return self._path

    def rules_payload(self, rules: dict[str, ScheduleRule]) -> dict[str, Any]:
        return {
            'rules': [rule.to_dict(persisted=True) for rule in rules.values()],
            'missed': self._missed_events,
            'pending': self._pending,
        }

    def install_rules(self, rules: dict[str, ScheduleRule]) -> None:
        with self._lock:
            self._rules = rules

    def _load_and_check_missed(self) -> None:
        raw = read_json(self._path, {'rules': []}, quarantine=True)
        # The built-in foster auto-renewal was removed; drop its leftover notices.
        raw_missed = raw.get('missed')
        self._missed_events = [
            entry for entry in (raw_missed if isinstance(raw_missed, list) else [])
            if isinstance(entry, dict) and entry.get('kind') != 'foster'
        ]
        now = self._now()
        now_utc = now.astimezone(timezone.utc)
        loaded_rules: dict[str, ScheduleRule] = {}
        raw_rules = raw.get('rules')
        for item in (raw_rules if isinstance(raw_rules, list) else []):
            try:
                rule = ScheduleRule.from_dict(item)
                prev_next = parse_iso_dt(rule.next_run_at, default_tz=now.tzinfo) if rule.enabled else None
            except (KeyError, TypeError, ValueError, AttributeError):
                logger.error('忽略无法读取的定时计划记录: %r', item)
                continue
            if rule.enabled:
                if prev_next is not None and prev_next.astimezone(timezone.utc) < now_utc:
                    rule.missed_at = rule.next_run_at
                    rule.missed_reason = f'控制台关闭期间错过了计划时间 {rule.next_run_at}'
                    self._missed_events.append({
                        'kind': 'schedule',
                        'rule_id': rule.id,
                        'name': rule.name,
                        'device_id': rule.device_id,
                        'missed_at': rule.missed_at,
                        'reason': rule.missed_reason,
                    })
                    if rule.kind == 'once':
                        rule.enabled = is_countdown_rule(rule)
                        rule.next_run_at = ''
                    else:
                        self._recompute_loaded_rule(rule, now)
                elif prev_next is None:
                    self._recompute_loaded_rule(rule, now)
            loaded_rules[rule.id] = rule

        # Occurrences that were recorded as fired but whose hand-off never finished (crash in
        # between). Never re-run them after a restart; make each undelivered one visible.
        for entry in raw.get('pending') or []:
            occurrence_id = str(entry.get('occurrence_id') or '')
            if not occurrence_id or entry.get('kind') == 'foster' or self._is_delivered(occurrence_id):
                continue
            rule = loaded_rules.get(str(entry.get('rule_id') or ''))
            if rule is not None:
                rule.missed_at = str(entry.get('due_at') or '')
                rule.missed_reason = UNDELIVERED_REASON
            self._missed_events.append(self._undelivered_notice(entry, UNDELIVERED_REASON))
        self._pending = []

        self._rules = loaded_rules
        self._save_locked()

    def _recompute_loaded_rule(self, rule: ScheduleRule, now: datetime) -> None:
        try:
            nxt = compute_next_run(rule, now, tz=now.tzinfo if self._custom_clock else 'local')
        except ValueError as exc:
            # One unusable saved rule must not stop the others from loading.
            rule.next_run_at, rule.last_error = '', f'计划时间无效: {exc}'
            logger.error('定时计划 %s 的时间无效，已停止排期: %s', rule.name, exc)
        else:
            rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''

    @staticmethod
    def _undelivered_notice(entry: dict[str, Any], reason: str) -> dict[str, Any]:
        return {
            'kind': str(entry.get('kind') or 'schedule'),
            'rule_id': str(entry.get('rule_id') or ''),
            'name': str(entry.get('name') or ''),
            'device_id': str(entry.get('device_id') or ''),
            'missed_at': str(entry.get('due_at') or ''),
            'reason': reason,
        }

    def start_background(self, *, poll_seconds: float = 5.0) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            thread = threading.Thread(
                target=self._loop,
                args=(poll_seconds,),
                name='yys-console-scheduler',
                daemon=True,
            )
            self._thread = thread
        thread.start()

    def stop_background(self) -> None:
        self._stop_event.set()
        with self._lock:
            thread = self._thread
            self._thread = None
        if thread is not None:
            thread.join(timeout=3.0)

    def _loop(self, poll_seconds: float) -> None:
        while not self._stop_event.is_set():
            try:
                self.tick()
                self._last_loop_error = ''
            except Exception as exc:
                # Log once per distinct error instead of every poll.
                if repr(exc) != self._last_loop_error:
                    self._last_loop_error = repr(exc)
                    logger.exception('定时计划检查失败')
            self._stop_event.wait(timeout=poll_seconds)

    def list_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                'rules': [rule.to_dict() for rule in self._rules.values()],
                'missed': list(self._missed_events),
            }

    def get_rule(self, rule_id: str) -> ScheduleRule | None:
        with self._lock:
            rule = self._rules.get(rule_id)
            return replace(rule) if rule is not None else None

    def clear_missed(self) -> None:
        with self._lock:
            self._missed_events.clear()
            for rule in self._rules.values():
                rule.missed_at = ''
                rule.missed_reason = ''
            self._save_locked()

    def _set_next_rule_run(self, rule: ScheduleRule) -> None:
        if rule.enabled:
            now = self._now()
            nxt = compute_next_run(rule, now, tz=now.tzinfo if self._custom_clock else 'local')
            if rule.kind == 'once' and nxt is None and not is_countdown_rule(rule):
                raise ValueError('单次计划时间必须晚于当前时间')
            rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''
        else:
            rule.next_run_at = ''

    @staticmethod
    def validate_rule(rule: ScheduleRule) -> None:
        if rule.kind not in ('daily', 'interval', 'once') or rule.target_type not in ('task', 'preset'):
            raise ValueError('计划类型或执行目标类型无效')
        if (type(rule.interval_minutes) is not int or rule.interval_minutes < 1 or not rule.weekdays
                or any(type(day) is not int or day not in range(7) for day in rule.weekdays)):
            raise ValueError('计划间隔或执行星期无效')
        validate_schedule_retry_settings(rule.retry_limit, rule.retry_delay_minutes)
        _parse_hhmm(rule.time_hhmm)

    def prepare_imported_rule(self, rule: ScheduleRule) -> ScheduleRule:
        """Recompute local timing without carrying over executions, misses or retry identity."""
        self.validate_rule(rule)
        now = self._now()
        nxt = compute_next_run(replace(rule, enabled=True), now, tz=now.tzinfo if self._custom_clock else 'local')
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
                same_target = previous is not None and (previous.target_type, previous.target_key) == (
                    rule.target_type, rule.target_key,
                )
                rule = replace(rule, cut_in=previous.cut_in if same_target else default_cut_in)
            if previous is not None and _same_schedule_timing(previous, rule):
                rule = replace(rule, next_run_at=previous.next_run_at, last_run_at=previous.last_run_at,
                               missed_at=previous.missed_at, missed_reason=previous.missed_reason,
                               last_error=previous.last_error)
            else:
                self._set_next_rule_run(rule)
            retry_inputs = ('enabled', 'device_id', 'target_type', 'target_key', 'times', 'options',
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

    def reschedule_from_countdown(self, device_id: str, item: QueueItem, due: float) -> bool:
        now = self._now()
        if not 0 < due - now.timestamp() <= 100 * 3600:
            return False
        when = datetime.fromtimestamp(math.ceil(due), timezone.utc).astimezone(
            now.tzinfo if self._custom_clock else None,
        )
        next_run = when.isoformat(timespec='seconds')
        renewal_id = _countdown_rule_id(device_id, item.task)

        def same_task(rule: ScheduleRule) -> bool:
            return (rule.device_id == device_id and rule.target_type == 'task'
                    and rule.target_key in (item.task, item.task_name))

        with self._lock:
            source = self._rules.get(item.schedule_id)
            if item.schedule_id and source is None:
                return False  # The plan was removed while its task ran.
            previous = self._rules.get(renewal_id)
            if source and same_task(source) and source.kind != 'once':
                previous = source
            elif previous is None:
                previous = min((rule for rule in self._rules.values()
                                if same_task(rule) and rule.enabled and rule.kind != 'once' and rule.next_run_at),
                               key=lambda rule: parse_iso_dt(rule.next_run_at).timestamp(), default=None)
            if previous is not None:
                if not same_task(previous) or not previous.enabled:
                    return False
                details = (item.result or {}).get('details') or {}
                if (item.task == 'guild' and previous.kind == 'interval'
                        and details.get('guild_renewal') in ('cooldown', 'cooldown_unread')):
                    scheduled = parse_iso_dt(previous.next_run_at, default_tz=now.tzinfo)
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
                    kind='once', run_at=next_run, next_run_at=next_run, target_key=item.task,
                    times=item.times if guild else None,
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
                prefix = _auto_schedule_prefix(rule)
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

    def tick(self) -> list[str]:
        """Evaluate due rules once; return fired IDs.

        Hand-off: "fired" and "pending delivery" are recorded in one atomic write, the queue
        de-duplicates by occurrence_id, and the pending entry is cleared after delivery. A crash
        anywhere in between is detected at the next start and shown as a notice (never re-run).
        """
        with self._tick_lock:
            return self._tick()

    def _tick(self) -> list[str]:
        if self._on_poll:
            try:
                self._on_poll()
                self._last_poll_error = ''
            except Exception as exc:
                # Housekeeping of finished tasks must not stop the schedules from firing.
                if repr(exc) != self._last_poll_error:
                    self._last_poll_error = repr(exc)
                    logger.exception('任务完成记录整理失败')
        now = self._now()
        now_utc = now.astimezone(timezone.utc)
        due_rules: list[tuple[ScheduleRule, dict[str, Any]]] = []

        with self._lock:
            backup = ({key: replace(rule) for key, rule in self._rules.items()}, list(self._pending))
            for rule in self._rules.values():
                if not rule.enabled or not rule.next_run_at:
                    continue
                try:
                    target_dt = parse_iso_dt(rule.next_run_at, default_tz=now.tzinfo)
                    if target_dt is None or target_dt.astimezone(timezone.utc) > now_utc:
                        continue
                    nxt = None if rule.kind == 'once' else compute_next_run(
                        rule, now, tz=now.tzinfo if self._custom_clock else 'local')
                except (ValueError, OverflowError) as exc:
                    # One unusable rule must not keep the other rules from firing.
                    error = f'计划时间无效: {exc}'
                    if rule.last_error != error:
                        rule.last_error = error
                        logger.error('定时计划 %s 的时间无效，已跳过: %s', rule.name, exc)
                    continue
                entry = {'occurrence_id': f'{rule.id}@{rule.next_run_at}', 'kind': 'schedule',
                         'rule_id': rule.id, 'name': rule.name, 'device_id': rule.device_id,
                         'due_at': rule.next_run_at}
                rule.last_run_at = now.isoformat(timespec='seconds')
                if rule.kind == 'once':
                    rule.enabled = is_countdown_rule(rule) or rule.retry_limit > 0
                rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''
                due_rules.append((replace(rule), entry))

            if due_rules:
                self._pending.extend(entry for _rule, entry in due_rules)
                try:
                    self._save_locked()
                except BaseException:
                    # Nothing was recorded, so nothing may be delivered: undo and retry next tick.
                    self._rules, self._pending = backup
                    raise

        fired: list[str] = []
        for rule, entry in due_rules:
            if self._deliver(entry, lambda rule=rule, entry=entry: self._on_trigger(rule, entry['occurrence_id'])):
                fired.append(rule.id)
                self._broadcaster.publish({
                    'type': 'schedule_fired',
                    'rule_id': rule.id,
                    'name': rule.name,
                    'device_id': rule.device_id,
                    'ts': now.isoformat(timespec='seconds'),
                })

        return fired

    def _deliver(self, entry: dict[str, Any], hand_off: Callable[[], None]) -> bool:
        """Run one hand-off; returns whether the occurrence reached the queue."""
        occurrence_id = entry['occurrence_id']
        error = ''
        try:
            hand_off()
            delivered = True
        except Exception as exc:
            error = str(exc) or type(exc).__name__
            delivered = self._is_delivered(occurrence_id)  # e.g. queued, but auto-start failed
            logger.warning('计划 %s 交付失败: %s', entry['name'], error)
        notice = None
        with self._lock:
            self._pending = [item for item in self._pending if item.get('occurrence_id') != occurrence_id]
            rule = self._rules.get(entry['rule_id'])
            if rule is not None:
                rule.last_error = (f'已加入队列，但自动开始失败: {error}' if delivered else error) if error else ''
            if not delivered:
                reason = f'计划到点但没能加入队列: {error}'
                if rule is not None:
                    rule.missed_at, rule.missed_reason = entry['due_at'], reason
                notice = self._undelivered_notice(entry, reason)
                self._missed_events.append(notice)
            try:
                self._save_locked()
            except OSError:
                logger.exception('保存计划 %s 的交付结果失败，将继续处理其余到期计划', entry['name'])
        if notice:
            self._broadcaster.publish({'type': 'schedule_missed', **notice})
        return delivered
