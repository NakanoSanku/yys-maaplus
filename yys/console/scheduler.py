"""Scheduling engine: daily/interval/once rules, DST-safe computation, and foster.json."""
from __future__ import annotations

from datetime import datetime, time as dt_time, timedelta, timezone
from pathlib import Path
import threading
import math
from typing import Any, Callable

from ..bootstrap import ROOT
from .logs import EventBroadcaster
from .models import FosterScheduleConfig, ScheduleRule, now_dt, read_json, write_json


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


def same_instant(left: str, right: str) -> bool:
    a, b = parse_iso_dt(left), parse_iso_dt(right)
    return a is not None and b is not None and a.timestamp() == b.timestamp()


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


def read_foster_state(workspace_dir: Path, *, tz: Any = None, state_root: Path | None = None) -> dict[str, Any]:
    """Read `.maaplus/state/foster.json` written by FosterDeadline (epoch seconds `next_due`)."""
    from .paths import within_project
    path = within_project(workspace_dir / '.maaplus/state/foster.json', workspace_dir)
    if state_root is not None and (state_root / 'foster.json').is_file():
        path = within_project(state_root / 'foster.json', workspace_dir)
    if not path.is_file():
        return {'exists': False, 'path': str(path), 'next_due_epoch': 0.0, 'next_due_at': '', 'reason': ''}
    try:
        raw = read_json(path, {})
        next_due = raw.get('next_due', 0.0)
        if type(next_due) not in (int, float) or not math.isfinite(next_due) or next_due < 0:
            raise ValueError('Invalid foster deadline')
        if next_due:
            datetime.fromtimestamp(next_due, tz=timezone.utc)
    except Exception as exc:
        return {'exists': False, 'path': str(path), 'next_due_epoch': 0.0, 'next_due_at': '', 'reason': f'Invalid foster timer: {exc}'}
    reason = str(raw.get('reason') or '')
    target_tz = tz or now_dt().tzinfo
    if next_due > 0:
        due_dt = datetime.fromtimestamp(next_due, tz=timezone.utc).astimezone(target_tz)
        due_iso = due_dt.isoformat(timespec='seconds')
    else:
        due_iso = ''
    return {
        'exists': True,
        'path': str(path),
        'next_due_epoch': next_due,
        'next_due_at': due_iso,
        'reason': reason,
    }


class ScheduleManager:
    """Manages persisted cron/interval/once rules, foster due checks, and missed notices."""

    def __init__(
        self,
        workspace_dir: Path,
        *,
        broadcaster: EventBroadcaster,
        on_trigger: Callable[[ScheduleRule], None],
        on_foster_trigger: Callable[[FosterScheduleConfig, str], None],
        clock: Callable[[], datetime] | None = None,
        foster_state_root: Callable[[str], Path | None] | None = None,
    ) -> None:
        self._workspace_dir = workspace_dir
        self._path = workspace_dir / '.maaplus/console/schedules.json'
        self._broadcaster = broadcaster
        self._on_trigger = on_trigger
        self._on_foster_trigger = on_foster_trigger
        self._clock = clock or now_dt
        self._custom_clock = clock is not None
        self._foster_state_root = foster_state_root or (lambda _device: None)

        self._lock = threading.Lock()
        self._rules: dict[str, ScheduleRule] = {}
        self._foster = FosterScheduleConfig()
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
        payload = {
            'rules': [rule.to_dict() for rule in self._rules.values()],
            'foster': self._foster.to_dict(),
            'missed': self._missed_events,
        }
        write_json(self._path, payload)

    def _load_and_check_missed(self) -> None:
        raw = read_json(self._path, {'rules': [], 'foster': {}})
        self._missed_events = list(raw.get('missed') or [])
        now = self._now()
        now_utc = now.astimezone(timezone.utc)
        loaded_rules: dict[str, ScheduleRule] = {}
        for item in raw.get('rules') or []:
            rule = ScheduleRule.from_dict(item)
            if rule.enabled:
                prev_next = parse_iso_dt(rule.next_run_at, default_tz=now.tzinfo)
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
                        rule.enabled = False
                        rule.next_run_at = ''
                    else:
                        nxt = compute_next_run(rule, now, tz=now.tzinfo if self._custom_clock else 'local')
                        rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''
                elif prev_next is None:
                    nxt = compute_next_run(rule, now, tz=now.tzinfo if self._custom_clock else 'local')
                    rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''
            loaded_rules[rule.id] = rule

        foster = FosterScheduleConfig.from_dict(raw.get('foster') or {})
        foster_state = read_foster_state(self._workspace_dir, tz=now.tzinfo,
                                       state_root=self._foster_state_root(foster.device_id))
        if foster.auto_refoster and foster_state['next_due_at']:
            due_dt = parse_iso_dt(foster_state['next_due_at'], default_tz=now.tzinfo)
            due_key = foster_state['next_due_at']
            if due_dt is not None and due_dt.astimezone(timezone.utc) < now_utc and not same_instant(foster.last_triggered_due, due_key):
                foster.missed_due_at = due_key
                foster.last_triggered_due = due_key
                self._missed_events.append({
                    'kind': 'foster',
                    'rule_id': 'foster',
                    'name': '寄养到期自动续期',
                    'device_id': foster.device_id,
                    'missed_at': due_key,
                    'reason': f'控制台关闭期间错过了寄养到期时间 {due_key}',
                })

        self._rules = loaded_rules
        self._foster = foster
        self._save_locked()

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
            except Exception:
                pass
            self._stop_event.wait(timeout=poll_seconds)

    def list_state(self) -> dict[str, Any]:
        now = self._now()
        with self._lock:
            device_id = self._foster.device_id
        foster_state = read_foster_state(self._workspace_dir, tz=now.tzinfo,
                                       state_root=self._foster_state_root(device_id))
        with self._lock:
            return {
                'rules': [rule.to_dict() for rule in self._rules.values()],
                'foster': {**self._foster.to_dict(), **foster_state},
                'missed': list(self._missed_events),
            }

    def clear_missed(self) -> None:
        with self._lock:
            self._missed_events.clear()
            for rule in self._rules.values():
                rule.missed_at = ''
                rule.missed_reason = ''
            self._foster.missed_due_at = ''
            self._save_locked()

    def upsert_rule(self, rule: ScheduleRule) -> ScheduleRule:
        now = self._now()
        if rule.kind not in ('daily', 'interval', 'once') or rule.target_type not in ('task', 'preset'):
            raise ValueError('Invalid schedule kind or target type')
        if rule.interval_minutes < 1 or not rule.weekdays or any(day not in range(7) for day in rule.weekdays):
            raise ValueError('Invalid interval or weekday mask')
        _parse_hhmm(rule.time_hhmm)
        if rule.enabled:
            nxt = compute_next_run(rule, now, tz=now.tzinfo if self._custom_clock else 'local')
            if rule.kind == 'once' and nxt is None:
                raise ValueError('单次计划时间必须晚于当前时间')
            rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''
        else:
            rule.next_run_at = ''
        with self._lock:
            self._rules[rule.id] = rule
            self._save_locked()
        return rule

    def delete_rule(self, rule_id: str) -> None:
        with self._lock:
            if rule_id not in self._rules:
                raise KeyError(f'Unknown schedule: {rule_id}')
            del self._rules[rule_id]
            self._save_locked()

    def update_foster(self, *, auto_refoster: bool, device_id: str, auto_start: bool = True) -> dict[str, Any]:
        if auto_refoster and not device_id:
            raise ValueError('Select a device for automatic fostering')
        now = self._now()
        state = read_foster_state(self._workspace_dir, tz=now.tzinfo,
                                 state_root=self._foster_state_root(device_id))
        missed = None
        with self._lock:
            newly_enabled = auto_refoster and (not self._foster.auto_refoster or self._foster.device_id != device_id)
            if self._foster.device_id != device_id:
                self._foster.last_triggered_due = ''
            if newly_enabled and state['next_due_epoch'] and state['next_due_epoch'] <= now.timestamp():
                self._foster.last_triggered_due = state['next_due_at']
                self._foster.missed_due_at = state['next_due_at']
                missed = {'kind': 'foster', 'rule_id': 'foster', 'name': '寄养到期自动续期',
                          'device_id': device_id, 'missed_at': state['next_due_at'],
                          'reason': '启用时寄养期限已过；不自动补跑'}
                self._missed_events.append(missed)
            self._foster.auto_refoster = auto_refoster
            self._foster.device_id = device_id
            self._foster.auto_start = auto_start
            if not auto_refoster:
                self._foster.missed_due_at = ''
            self._save_locked()
        if missed:
            self._broadcaster.publish({'type': 'schedule_missed', **missed})
        return self.list_state()['foster']

    def tick(self) -> list[str]:
        """Evaluate due rules and foster due timer once; return fired IDs."""
        now = self._now()
        now_utc = now.astimezone(timezone.utc)
        due_rules: list[ScheduleRule] = []
        fire_foster: tuple[FosterScheduleConfig, str] | None = None

        with self._lock:
            changed = False
            for rule in self._rules.values():
                if not rule.enabled or not rule.next_run_at:
                    continue
                target_dt = parse_iso_dt(rule.next_run_at, default_tz=now.tzinfo)
                if target_dt is not None and target_dt.astimezone(timezone.utc) <= now_utc:
                    rule.last_run_at = now.isoformat(timespec='seconds')
                    if rule.kind == 'once':
                        rule.enabled = False
                        rule.next_run_at = ''
                    else:
                        nxt = compute_next_run(rule, now, tz=now.tzinfo if self._custom_clock else 'local')
                        rule.next_run_at = nxt.isoformat(timespec='seconds') if nxt else ''
                    due_rules.append(ScheduleRule.from_dict(rule.to_dict()))
                    changed = True

            foster_state = read_foster_state(self._workspace_dir, tz=now.tzinfo,
                                           state_root=self._foster_state_root(self._foster.device_id))
            if self._foster.auto_refoster and self._foster.device_id and foster_state['next_due_at']:
                due_iso = foster_state['next_due_at']
                due_dt = parse_iso_dt(due_iso, default_tz=now.tzinfo)
                if due_dt is not None and due_dt.astimezone(timezone.utc) <= now_utc and not same_instant(self._foster.last_triggered_due, due_iso):
                    self._foster.last_triggered_due = due_iso
                    fire_foster = (FosterScheduleConfig.from_dict(self._foster.to_dict()), due_iso)
                    changed = True
            if changed:
                self._save_locked()

        fired: list[str] = []
        for rule in due_rules:
            try:
                self._on_trigger(rule)
                fired.append(rule.id)
                self._broadcaster.publish({
                    'type': 'schedule_fired',
                    'rule_id': rule.id,
                    'name': rule.name,
                    'device_id': rule.device_id,
                    'ts': now.isoformat(timespec='seconds'),
                })
            except Exception as exc:
                with self._lock:
                    if rule.id in self._rules:
                        self._rules[rule.id].last_error = str(exc)
                        self._save_locked()

        if fire_foster is not None:
            foster_cfg, due_iso = fire_foster
            self._on_foster_trigger(foster_cfg, due_iso)
            fired.append('foster')
            self._broadcaster.publish({
                'type': 'schedule_fired',
                'rule_id': 'foster',
                'name': '寄养到期自动续期',
                'device_id': foster_cfg.device_id,
                'due_at': due_iso,
            })

        return fired
