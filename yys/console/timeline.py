"""Read-only timeline projection and duration estimation for the web console."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import math
import statistics
from typing import Any

from ..settings import Settings
from ..tasks import ALL_TASKS
from .config_store import resolve_config_path, validate_toml_text
from .history import _parse_run_jsonl, _run_roots, load_queue_history, scan_run_history
from .models import QueueItem, QueuePreset, ScheduleRule
from .scheduler import compute_next_run, parse_iso_dt, same_instant
from .task_settings import NON_BATTLE_ONCE_KEYS

DEFAULT_UNIT_SECONDS: dict[str, int] = {
    'solo': 45,
    'sougenbi': 45,
    'spirit': 45,
    'awakening': 45,
    'personal': 45,
    'guild': 45,
    'team': 45,
    'digui': 45,
    'secret': 45,
    'qiling': 45,
    'hero_experience': 45,
    'hero_skill': 45,
    'investigation': 45,
    'duel': 45,
    'dojo': 45,
    'ultra': 45,
    'lbs': 45,
    'hyakki': 45,
    'dark_domain': 45,
    'bounty': 45,
    'exploration': 120,
    'daily': 180,
    'foster': 180,
    'scroll': 180,
    'signin': 60,
    'agency': 60,
    'mail': 60,
    'share': 60,
    'bond': 60,
    'flower': 60,
    'shop': 60,
    'weekly_shop': 60,
    'illustration': 60,
    'courtyard_bonus': 60,
    'liudao': 420,
    'liudao_jue': 420,
}

ACTIVE_WORKER_STATES = {'starting', 'running', 'pausing', 'paused'}
PAUSED_WORKER_STATES = {'pausing', 'paused'}
MAX_RULE_OCCURRENCES = 50
HISTORY_WINDOW_HOURS = 12
HISTORY_ENTRY_LIMIT = 10
SOURCE_ORDER = {'history': 0, 'running': 1, 'queue': 2, 'schedule': 3, 'foster': 4}

TASK_SPEC_MAP = {spec.key: spec for spec in ALL_TASKS}
TASK_KEY_BY_NAME = {spec.name: spec.key for spec in ALL_TASKS}


def _history_date(value: Any, tz: Any) -> datetime | None:
    """Incomplete/corrupt trace rows must not break a read-only projection."""
    try:
        return parse_iso_dt(str(value or ''), default_tz=tz)
    except (ValueError, OverflowError):
        return None


def _count(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (ValueError, TypeError, OverflowError):
        return 0


def _normalize_task(raw_task: str, explicit_name: str = '') -> tuple[str, str]:
    key = str(raw_task or '').strip()
    if key in TASK_SPEC_MAP:
        return key, TASK_SPEC_MAP[key].name
    if key in TASK_KEY_BY_NAME:
        resolved = TASK_KEY_BY_NAME[key]
        return resolved, TASK_SPEC_MAP[resolved].name
    return key, explicit_name or key


def _duration_float(started_at: str, finished_at: str, *, tz: Any = None) -> float | None:
    start_dt = _history_date(started_at, tz)
    end_dt = _history_date(finished_at, tz)
    if start_dt is None or end_dt is None:
        return None
    delta = (end_dt.astimezone(timezone.utc) - start_dt.astimezone(timezone.utc)).total_seconds()
    return delta if delta > 0 else None


def compute_unit_estimates(workspace_dir: Path, *, tz: Any = None) -> dict[str, tuple[float, str]]:
    """Compute per-unit median duration (seconds) per task_key from queue & trace history."""
    samples: dict[str, list[float]] = {}
    seen_run_ids: set[str] = set()

    for item in load_queue_history(workspace_dir):
        run_id = str(item.get('run_id') or '').strip()
        if run_id:
            seen_run_ids.add(run_id)
        if item.get('status') != 'done':
            continue
        task_key, _ = _normalize_task(str(item.get('task') or ''))
        dur = _duration_float(str(item.get('started_at') or ''), str(item.get('finished_at') or ''), tz=tz)
        if not task_key or dur is None:
            continue
        completed = _count(item.get('completed'))
        if task_key in NON_BATTLE_ONCE_KEYS:
            units = 1
        elif completed > 0:
            units = completed
        else:
            # A successful return can mean no tickets/targets, not completed units.
            continue
        samples.setdefault(task_key, []).append(dur / units)

    for runs_root in _run_roots(workspace_dir):
        if not runs_root.is_dir():
            continue
        for run_dir in runs_root.iterdir():
            if not run_dir.is_dir() or run_dir.name in seen_run_ids or not run_dir.resolve().is_relative_to(runs_root):
                continue
            if not (run_dir / 'run.jsonl').resolve().is_relative_to(run_dir.resolve()):
                continue
            parsed = _parse_run_jsonl(run_dir / 'run.jsonl')
            if parsed.get('outcome') != 'done':
                continue
            task_key, _ = _normalize_task(str(parsed.get('task') or ''))
            dur = _duration_float(str(parsed.get('started_at') or ''), str(parsed.get('finished_at') or ''), tz=tz)
            if not task_key or dur is None:
                continue
            completed = _count((parsed.get('counts') or {}).get('completed'))
            if task_key not in NON_BATTLE_ONCE_KEYS and completed == 0:
                continue
            units = 1 if task_key in NON_BATTLE_ONCE_KEYS else completed
            samples.setdefault(task_key, []).append(dur / units)

    return {key: (float(statistics.median(values)), 'history') for key, values in samples.items() if values}


def estimate_task_duration(
    task_key: str,
    times: int,
    *,
    unit_estimates: dict[str, tuple[float, str]],
    completed: int = 0,
) -> tuple[int | None, str, int]:
    """Return `(estimate_seconds, estimate_basis, remaining_seconds)` for `task_key` and `times`."""
    if task_key in unit_estimates:
        unit_sec, basis = unit_estimates[task_key]
    elif task_key in DEFAULT_UNIT_SECONDS:
        unit_sec, basis = float(DEFAULT_UNIT_SECONDS[task_key]), 'default'
    else:
        return None, 'unknown', 0

    if not math.isfinite(unit_sec) or unit_sec <= 0:
        return None, 'unknown', 0

    eff_times = max(1, int(times))
    total_sec = max(1, round(unit_sec * eff_times))
    if completed >= eff_times:
        rem_sec = 0
    else:
        rem_sec = max(1, round(unit_sec * (eff_times - max(0, int(completed)))))
    return total_sec, basis, rem_sec


def _resolve_task_times(
    task_key: str,
    explicit_times: int | None,
    device_settings: Settings,
) -> int:
    if explicit_times is not None:
        return max(1, int(explicit_times))
    if task_key in NON_BATTLE_ONCE_KEYS:
        return 1
    sec = getattr(device_settings, task_key, None)
    if sec is not None and hasattr(sec, 'times'):
        return max(1, int(sec.times))
    return 1


def _load_device_settings(workspace_dir: Path, config_file: str, default_settings: Settings) -> Settings:
    try:
        path = resolve_config_path(config_file or 'config.toml', workspace_dir)
        if path.is_file():
            return validate_toml_text(path.read_text(encoding='utf-8-sig'), path)
    except Exception:
        pass
    return default_settings


def _make_entry(
    *,
    entry_id: str,
    device_id: str,
    device_name: str,
    source: str,
    task_key: str,
    task_name: str,
    times: int,
    completed: int,
    status: str,
    expected_start: datetime,
    expected_end: datetime,
    estimate_seconds: int | None,
    estimate_basis: str,
    planned_at: str = '',
    schedule_id: str = '',
    schedule_name: str = '',
    queue_item_id: str = '',
    auto_start: bool = True,
    note: str = '',
) -> dict[str, Any]:
    return {
        'id': entry_id,
        'device_id': device_id,
        'device_name': device_name,
        'source': source,
        'task_key': task_key,
        'task_name': task_name,
        'times': times,
        'completed': completed,
        'status': status,
        'planned_at': planned_at,
        'expected_start': expected_start.isoformat(timespec='seconds'),
        'expected_end': expected_end.isoformat(timespec='seconds'),
        'estimate_seconds': estimate_seconds,
        'estimate_basis': estimate_basis,
        'schedule_id': schedule_id,
        'schedule_name': schedule_name,
        'queue_item_id': queue_item_id,
        'auto_start': auto_start,
        'note': note,
    }


def _expand_rule_occurrences(
    rule: ScheduleRule,
    window_start: datetime,
    window_end: datetime,
    *,
    tz_arg: Any,
) -> list[datetime]:
    if not rule.enabled:
        return []
    target_tz = window_start.tzinfo
    window_start_utc = window_start.astimezone(timezone.utc)
    window_end_utc = window_end.astimezone(timezone.utc)
    try:
        existing = parse_iso_dt(rule.next_run_at, default_tz=target_tz) if rule.next_run_at else None
        if existing is not None and existing.astimezone(timezone.utc) >= window_start_utc:
            occ: datetime | None = existing.astimezone(target_tz)
        else:
            occ = compute_next_run(rule, window_start - timedelta(microseconds=1), tz=tz_arg)
        occurrences: list[datetime] = []
        while occ is not None and len(occurrences) < MAX_RULE_OCCURRENCES:
            if occ.astimezone(timezone.utc) > window_end_utc:
                break
            occ_local = occ.astimezone(target_tz) if occ.tzinfo else occ.replace(tzinfo=target_tz)
            occurrences.append(occ_local)
            occ = compute_next_run(rule, occ_local, tz=tz_arg)
        return occurrences
    except ValueError:
        return []


def _collect_device_future_entries(
    *,
    dev_id: str,
    dev_name: str,
    worker_snap: dict[str, Any],
    queue_items: list[QueueItem],
    rules: list[ScheduleRule],
    rule_names: dict[str, str],
    foster_cfg: dict[str, Any],
    presets: dict[str, QueuePreset],
    device_settings: Settings,
    unit_estimates: dict[str, tuple[float, str]],
    current_now: datetime,
    window_end: datetime,
    tz_arg: Any,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    worker_state = str(worker_snap.get('state') or 'idle')
    is_active = worker_state in ACTIVE_WORKER_STATES
    is_paused = worker_state in PAUSED_WORKER_STATES
    seen_queue_ids: set[str] = set()
    busy_until = current_now

    running_raw: dict[str, Any] | None = None
    if is_active and isinstance(worker_snap.get('current_item'), dict):
        running_raw = worker_snap['current_item']
    else:
        for item in queue_items:
            if item.status in ('running', 'paused'):
                running_raw = item.to_dict()
                break

    if running_raw is not None:
        item_id = str(running_raw.get('id') or '')
        seen_queue_ids.add(item_id)
        task_key, task_name = _normalize_task(str(running_raw.get('task') or ''), str(running_raw.get('task_name') or ''))
        eff_times = _resolve_task_times(task_key, running_raw.get('times'), device_settings)
        completed = _count(running_raw.get('completed'))
        if task_key in NON_BATTLE_ONCE_KEYS:
            # daily reports completed child tasks, not completed daily runs.
            completed = 0
        est_sec, basis, rem_sec = estimate_task_duration(
            task_key, eff_times, unit_estimates=unit_estimates, completed=completed,
        )
        started_dt = parse_iso_dt(str(running_raw.get('started_at') or ''), default_tz=current_now.tzinfo) or current_now
        started_dt = started_dt.astimezone(current_now.tzinfo)
        exp_end = max(started_dt, current_now + timedelta(seconds=rem_sec))
        busy_until = max(busy_until, exp_end)
        sched_id = str(running_raw.get('schedule_id') or '')
        entries.append(_make_entry(
            entry_id=f'run-{item_id}',
            device_id=dev_id,
            device_name=dev_name,
            source='running',
            task_key=task_key,
            task_name=task_name,
            times=eff_times,
            completed=completed,
            status='paused' if is_paused else str(running_raw.get('status') or 'running'),
            expected_start=started_dt,
            expected_end=exp_end,
            estimate_seconds=est_sec,
            estimate_basis=basis,
            schedule_id=sched_id,
            schedule_name=rule_names.get(sched_id, ''),
            queue_item_id=item_id,
            auto_start=True,
            note='当前已暂停' if is_paused else '',
        ))

    cursor = busy_until
    # Idle queues are chained too, so the axis shows the order they will run in once started;
    # they do not push busy_until because nothing runs until the user presses 开始.
    idle_cursor = current_now
    for item in queue_items:
        if item.status != 'pending' or item.id in seen_queue_ids:
            continue
        task_key, task_name = _normalize_task(item.task, item.task_name)
        eff_times = _resolve_task_times(task_key, item.times, device_settings)
        est_sec, basis, _ = estimate_task_duration(task_key, eff_times, unit_estimates=unit_estimates)
        if is_active:
            start_dt = cursor
            end_dt = start_dt + timedelta(seconds=est_sec or 0)
            cursor = end_dt
            busy_until = max(busy_until, end_dt)
            status = item.status
            note = '当前已暂停' if is_paused else ''
        else:
            start_dt = idle_cursor
            end_dt = start_dt + timedelta(seconds=est_sec or 0)
            idle_cursor = end_dt
            status = 'waiting_start'
            note = '需要点开始'
        entries.append(_make_entry(
            entry_id=f'queue-{item.id}',
            device_id=dev_id,
            device_name=dev_name,
            source='queue',
            task_key=task_key,
            task_name=task_name,
            times=eff_times,
            completed=item.completed,
            status=status,
            expected_start=start_dt,
            expected_end=end_dt,
            estimate_seconds=est_sec,
            estimate_basis=basis,
            schedule_id=item.schedule_id,
            schedule_name=rule_names.get(item.schedule_id, ''),
            queue_item_id=item.id,
            auto_start=True,
            note=note,
        ))

    planned_events: list[tuple[datetime, int, str, Any]] = []
    for rule in rules:
        if not rule.enabled or rule.device_id != dev_id:
            continue
        for occ in _expand_rule_occurrences(rule, current_now, window_end, tz_arg=tz_arg):
            planned_events.append((occ, 0, rule.id, rule))

    if (
        foster_cfg.get('auto_refoster')
        and foster_cfg.get('device_id') == dev_id
        and foster_cfg.get('next_due_at')
        and not same_instant(str(foster_cfg.get('last_triggered_due') or ''), str(foster_cfg['next_due_at']))
    ):
        due_dt = parse_iso_dt(str(foster_cfg['next_due_at']), default_tz=current_now.tzinfo)
        if due_dt is not None and due_dt.astimezone(timezone.utc) <= window_end.astimezone(timezone.utc):
            planned_events.append((due_dt.astimezone(current_now.tzinfo), 1, 'foster', foster_cfg))

    planned_events.sort(key=lambda item: (item[0].astimezone(timezone.utc), item[1], item[2]))

    for occ_index, (planned_dt, kind_prio, _, obj) in enumerate(planned_events):
        effective_planned = max(planned_dt, current_now)
        start_dt = max(effective_planned, busy_until)
        delayed = busy_until.astimezone(timezone.utc) > effective_planned.astimezone(timezone.utc)
        delay_note = '前面任务未完成，会顺延' if delayed else ''
        planned_iso = planned_dt.isoformat(timespec='seconds')

        if kind_prio == 1:
            est_sec, basis, _ = estimate_task_duration('foster', 1, unit_estimates=unit_estimates)
            end_dt = start_dt + timedelta(seconds=est_sec or 0)
            busy_until = max(busy_until, end_dt)
            entries.append(_make_entry(
                entry_id=f'foster-{dev_id}-{planned_iso}',
                device_id=dev_id,
                device_name=dev_name,
                source='foster',
                task_key='foster',
                task_name=TASK_SPEC_MAP['foster'].name,
                times=1,
                completed=0,
                status='scheduled',
                planned_at=planned_iso,
                expected_start=start_dt,
                expected_end=end_dt,
                estimate_seconds=est_sec,
                estimate_basis=basis,
                schedule_id='foster',
                schedule_name='寄养到期自动续期',
                auto_start=bool(obj.get('auto_start', True)),
                note=delay_note,
            ))
            continue

        rule: ScheduleRule = obj
        if rule.target_type == 'preset':
            preset = presets.get(rule.target_key)
            if preset is None or not preset.items:
                entries.append(_make_entry(
                    entry_id=f'sched-{rule.id}-{occ_index}-missing',
                    device_id=dev_id,
                    device_name=dev_name,
                    source='schedule',
                    task_key=rule.target_key,
                    task_name=rule.name,
                    times=1,
                    completed=0,
                    status='scheduled',
                    planned_at=planned_iso,
                    expected_start=start_dt,
                    expected_end=start_dt,
                    estimate_seconds=None,
                    estimate_basis='unknown',
                    schedule_id=rule.id,
                    schedule_name=rule.name,
                    auto_start=rule.auto_start,
                    note='；'.join(filter(None, [delay_note, '关联预设不存在或为空，无法执行'])),
                ))
                continue
            preset_cursor = start_dt
            for sub_idx, raw_sub in enumerate(preset.items):
                sub_key, sub_name = _normalize_task(str(raw_sub.get('task') or ''))
                sub_times = _resolve_task_times(sub_key, raw_sub.get('times'), device_settings)
                est_sec, basis, _ = estimate_task_duration(sub_key, sub_times, unit_estimates=unit_estimates)
                sub_end = preset_cursor + timedelta(seconds=est_sec or 0)
                entries.append(_make_entry(
                    entry_id=f'sched-{rule.id}-{occ_index}-{sub_idx}-{sub_key}',
                    device_id=dev_id,
                    device_name=dev_name,
                    source='schedule',
                    task_key=sub_key,
                    task_name=sub_name,
                    times=sub_times,
                    completed=0,
                    status='scheduled',
                    planned_at=planned_iso,
                    expected_start=preset_cursor,
                    expected_end=sub_end,
                    estimate_seconds=est_sec,
                    estimate_basis=basis,
                    schedule_id=rule.id,
                    schedule_name=rule.name,
                    auto_start=rule.auto_start,
                    note=delay_note,
                ))
                preset_cursor = sub_end
            busy_until = max(busy_until, preset_cursor)
        else:
            task_key, task_name = _normalize_task(rule.target_key)
            eff_times = _resolve_task_times(task_key, rule.times, device_settings)
            est_sec, basis, _ = estimate_task_duration(task_key, eff_times, unit_estimates=unit_estimates)
            end_dt = start_dt + timedelta(seconds=est_sec or 0)
            busy_until = max(busy_until, end_dt)
            entries.append(_make_entry(
                entry_id=f'sched-{rule.id}-{occ_index}-{task_key}',
                device_id=dev_id,
                device_name=dev_name,
                source='schedule',
                task_key=task_key,
                task_name=task_name,
                times=eff_times,
                completed=0,
                status='scheduled',
                planned_at=planned_iso,
                expected_start=start_dt,
                expected_end=end_dt,
                estimate_seconds=est_sec,
                estimate_basis=basis,
                schedule_id=rule.id,
                schedule_name=rule.name,
                auto_start=rule.auto_start,
                note=delay_note,
            ))

    return entries


def _collect_history_entries(
    *,
    workspace_dir: Path,
    device_id: str,
    devices: dict[str, Any],
    rule_names: dict[str, str],
    default_settings: Settings,
    current_now: datetime,
) -> list[dict[str, Any]]:
    cutoff_utc = max(
        current_now.astimezone(timezone.utc) - timedelta(hours=HISTORY_WINDOW_HOURS),
        current_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc),
    )
    now_utc = current_now.astimezone(timezone.utc)
    records = scan_run_history(workspace_dir, limit=None, include_failures=False)
    eligible: list[tuple[datetime, dict[str, Any]]] = []

    for rec in records:
        outcome = str(rec.get('outcome') or '')
        if outcome not in ('done', 'failed', 'cancelled', 'skipped'):
            continue
        rec_dev_id = str(rec.get('device_id') or '')
        if device_id != 'all' and rec_dev_id != device_id:
            continue
        ts_dt = _history_date(rec.get('timestamp'), current_now.tzinfo)
        if ts_dt is None:
            continue
        ts_utc = ts_dt.astimezone(timezone.utc)
        if ts_utc < cutoff_utc or ts_utc > now_utc:
            continue
        eligible.append((ts_dt.astimezone(current_now.tzinfo), rec))

    eligible.sort(key=lambda pair: pair[0].astimezone(timezone.utc), reverse=True)
    history_entries: list[dict[str, Any]] = []
    for ts_dt, rec in eligible[:HISTORY_ENTRY_LIMIT]:
        task_key, task_name = _normalize_task(str(rec.get('task') or ''), str(rec.get('task_name') or ''))
        start_dt = _history_date(rec.get('started_at'), current_now.tzinfo) or ts_dt
        end_dt = _history_date(rec.get('finished_at'), current_now.tzinfo) or ts_dt
        start_dt = start_dt.astimezone(current_now.tzinfo)
        end_dt = max(start_dt, end_dt.astimezone(current_now.tzinfo))
        dur_sec = rec.get('duration_seconds')
        basis = 'history' if isinstance(dur_sec, int) and dur_sec > 0 else 'unknown'
        completed = _count(rec.get('completed'))
        eff_times = max(1, _count(rec.get('times')) or completed)
        if task_key in NON_BATTLE_ONCE_KEYS:
            eff_times = 1
            completed = int(rec.get('outcome') == 'done')
        rec_dev_id = str(rec.get('device_id') or '')
        dev_name = str(rec.get('device_name') or (devices[rec_dev_id].name if rec_dev_id in devices else ''))
        sched_id = str(rec.get('schedule_id') or '')
        history_entries.append(_make_entry(
            entry_id=f"hist-{rec.get('id') or rec.get('run_id')}",
            device_id=rec_dev_id,
            device_name=dev_name,
            source='history',
            task_key=task_key,
            task_name=task_name,
            times=eff_times,
            completed=completed,
            status=str(rec.get('outcome') or 'recorded'),
            expected_start=start_dt,
            expected_end=end_dt,
            estimate_seconds=int(dur_sec) if isinstance(dur_sec, int) and dur_sec > 0 else None,
            estimate_basis=basis,
            schedule_id=sched_id,
            schedule_name=rule_names.get(sched_id, ''),
            queue_item_id=str(rec.get('id') or '') if rec.get('source') == 'queue' else '',
            auto_start=True,
            note=str(rec.get('error') or ''),
        ))
    return history_entries


def build_timeline(
    service: Any,
    *,
    device_id: str = 'all',
    hours: int = 24,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute a sorted read-only timeline across running, queue, schedule, foster, and recent history."""
    if type(hours) is not int or not 1 <= hours <= 168:
        raise ValueError('hours must be between 1 and 168')
    target_device = str(device_id or 'all').strip() or 'all'
    current_now = now or service.scheduler._now()
    if current_now.tzinfo is None:
        current_now = current_now.astimezone()
    window_end = current_now + timedelta(hours=hours)
    tz_arg = current_now.tzinfo if now is not None or getattr(service.scheduler, '_custom_clock', False) else 'local'

    worker_snaps = service.pool.all_snapshots()
    sched_state = service.scheduler.list_state()
    with service._lock:
        devices = dict(service._devices)
        if target_device != 'all' and target_device not in devices:
            raise KeyError(f'Unknown device: {target_device}')
        queues = {
            dev_id: [QueueItem.from_dict(item.to_dict()) for item in items]
            for dev_id, items in service._queues.items()
        }
        presets = {
            preset_id: QueuePreset.from_dict(preset.to_dict())
            for preset_id, preset in service._presets.items()
        }

    default_settings = Settings()
    unit_estimates = compute_unit_estimates(service.workspace_dir, tz=current_now.tzinfo)
    rules = [ScheduleRule.from_dict(raw) for raw in sched_state['rules']]
    rule_names = {rule.id: rule.name for rule in rules}
    rule_names['foster'] = '寄养到期自动续期'
    foster_cfg = dict(sched_state['foster'])

    selected_device_ids = list(devices.keys()) if target_device == 'all' else [target_device]
    entries: list[dict[str, Any]] = []

    for dev_id in selected_device_ids:
        dev = devices[dev_id]
        dev_settings = _load_device_settings(service.workspace_dir, dev.config_file, default_settings)
        entries.extend(_collect_device_future_entries(
            dev_id=dev_id,
            dev_name=dev.name,
            worker_snap=worker_snaps.get(dev_id, {}),
            queue_items=queues.get(dev_id, []),
            rules=rules,
            rule_names=rule_names,
            foster_cfg=foster_cfg,
            presets=presets,
            device_settings=dev_settings,
            unit_estimates=unit_estimates,
            current_now=current_now,
            window_end=window_end,
            tz_arg=tz_arg,
        ))

    entries.extend(_collect_history_entries(
        workspace_dir=service.workspace_dir,
        device_id=target_device,
        devices=devices,
        rule_names=rule_names,
        default_settings=default_settings,
        current_now=current_now,
    ))

    def _sort_key(indexed: tuple[int, dict[str, Any]]) -> tuple[float, int, str, int]:
        seq_idx, entry = indexed
        dt = parse_iso_dt(entry['expected_start'], default_tz=current_now.tzinfo)
        ts = dt.astimezone(timezone.utc).timestamp() if dt else current_now.astimezone(timezone.utc).timestamp()
        return (ts, SOURCE_ORDER.get(entry['source'], 99), entry['device_id'], seq_idx)

    ordered = [entry for _, entry in sorted(enumerate(entries), key=_sort_key)]
    return {
        'now': current_now.isoformat(timespec='seconds'),
        'hours': hours,
        'device_id': target_device,
        'entries': ordered,
    }
