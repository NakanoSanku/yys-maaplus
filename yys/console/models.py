"""Shared console dataclasses, state constants, and atomic JSON helpers."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
import json
import logging
import math
from pathlib import Path
import shutil
from typing import Any, TypedDict
import uuid

from ..atomic_io import atomic_copy_file, atomic_write_text
from ..accounts import AccountConfig, account_id, parse_accounts, runtime_limit
from . import arbitration

logger = logging.getLogger(__name__)

QUEUE_STATUSES = (
    'pending',
    'running',
    'paused',
    'maintenance_wait',
    'done',
    'failed',
    'cancelled',
    'skipped',
    'window_missed',
)

TERMINAL_QUEUE_STATUSES = {'done', 'failed', 'cancelled', 'skipped', 'window_missed'}
MAX_SCHEDULE_RETRIES = 5
MAX_SCHEDULE_RETRY_DELAY_MINUTES = 120


def validate_schedule_retry_settings(limit: Any, delay: Any) -> None:
    if type(limit) is not int or not 0 <= limit <= MAX_SCHEDULE_RETRIES:
        raise ValueError(f'重试次数须为 0 到 {MAX_SCHEDULE_RETRIES} 的整数')
    if type(delay) is not int or not 1 <= delay <= MAX_SCHEDULE_RETRY_DELAY_MINUTES:
        raise ValueError(f'重试间隔须为 1 到 {MAX_SCHEDULE_RETRY_DELAY_MINUTES} 分钟的整数')


def queue_outcome(status: str, result: Any) -> str:
    """A handler that skipped its work also returns DONE to the MaaPlus scheduler."""
    if status == 'done' and isinstance(result, dict) and result.get('status') in ('skipped', 'not ported'):
        return 'skipped'
    return status


def now_dt() -> datetime:
    return datetime.now().astimezone()


def now_iso() -> str:
    return now_dt().isoformat(timespec='seconds')


def new_id(prefix: str) -> str:
    clean = ''.join(ch for ch in prefix.lower() if ch.isalnum() or ch in ('-', '_'))
    stem = clean.strip('_-') or 'item'
    return f'{stem}-{uuid.uuid4().hex[:8]}'


def read_json(path: Path, default: Any, *, quarantine: bool = False) -> Any:
    """Read a JSON file, or `default` when it is missing or empty.

    With `quarantine`, an unreadable file is copied to `<name>.corrupt-<time>` and `default`
    is returned, so one damaged state file cannot keep the console from starting.
    """
    if not path.is_file():
        return default
    try:
        raw = path.read_text(encoding='utf-8')
        if raw.strip():
            parsed = json.loads(raw)
            if quarantine and isinstance(default, (dict, list)) and type(parsed) is not type(default):
                raise ValueError(f'Expected {type(default).__name__}, got {type(parsed).__name__}')
            return parsed
    except (ValueError, RecursionError):
        if not quarantine:
            raise
        kept = path.with_name(f'{path.name}.corrupt-{now_dt():%Y%m%dT%H%M%S}')
        try:
            shutil.copyfile(path, kept)
        except OSError:
            logger.exception('状态文件 %s 已损坏，且无法另存副本', path)
        else:
            logger.error('状态文件 %s 已损坏，已另存为 %s，本次按空状态启动', path, kept.name)
        return default
    if quarantine:
        logger.error('状态文件 %s 是空文件，本次按空状态启动', path)
    return default


def write_json(path: Path, payload: Any, *, compact: bool = False) -> None:
    encoded = (json.dumps(payload, ensure_ascii=False, separators=(',', ':')) if compact
               else json.dumps(payload, ensure_ascii=False, indent=2))
    atomic_write_text(path, encoded + '\n')


@dataclass
class DeviceConfig:
    id: str
    name: str
    serial: str
    adb_path: str = 'adb'
    config_file: str = 'config.toml'
    enabled: bool = True
    safe_mode: bool = False
    identity: str = ''
    last_error: str = ''
    last_error_run_id: str = ''
    last_error_task: str = ''
    accounts: dict[str, AccountConfig] = field(default_factory=dict)
    # Loop the queue: each finished task goes back to the end of the queue.
    queue_loop: bool = False
    daily_runtime_limit_minutes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> DeviceConfig:
        return cls(
            id=str(raw['id']),
            name=str(raw.get('name') or raw['id']),
            serial=str(raw.get('serial') or ''),
            adb_path=str(raw.get('adb_path') or 'adb'),
            config_file=str(raw.get('config_file') or 'config.toml'),
            enabled=bool(raw.get('enabled', True)),
            safe_mode=bool(raw.get('safe_mode', False)),
            identity=str(raw.get('identity') or ''),
            last_error=str(raw.get('last_error') or ''),
            last_error_run_id=str(raw.get('last_error_run_id') or ''),
            last_error_task=str(raw.get('last_error_task') or ''),
            queue_loop=raw.get('queue_loop') is True, accounts=parse_accounts(raw.get('accounts', {})),
            daily_runtime_limit_minutes=runtime_limit(raw.get('daily_runtime_limit_minutes', 0)),
        )


class TaskRunParameters(TypedDict):
    times: int | None
    options: dict[str, Any]


@dataclass(slots=True)
class _QueueItemPayload:
    options: dict[str, Any]
    result: dict[str, Any] | None
    confirmed_challenge: dict[str, str | int | bool] | None
    run_parameters: TaskRunParameters | None


@dataclass
class QueueItem:
    id: str
    task: str
    task_name: str = ''
    times: int | None = None
    options: dict[str, Any] = field(default_factory=dict)
    status: str = 'pending'
    completed: int = 0
    result: dict[str, Any] | None = None
    error: str = ''
    report_path: str = ''
    created_at: str = ''
    started_at: str = ''
    finished_at: str = ''
    schedule_id: str = ''
    attempt_id: str = ''
    run_id: str = ''
    occurrence_id: str = ''  # schedule hand-off key: one occurrence adds at most one batch
    schedule_retry_attempt: int = 0
    cut_in: bool = False  # added by a schedule that cuts in ahead of the waiting queue
    # Set when the item belongs to a plan (组合方案): which plan run, and which round of it.
    group_id: str = ''
    group_name: str = ''
    round: int = 0
    rounds: int = 0
    plan_index: int = -1  # stable position in the loop template, including duplicate tasks
    account_id: str = ''
    squad_id: str = ''
    squad_recovery: bool = False
    refill_attempted: bool = False
    cleanup_attempted: bool = False
    resume_after_cleanup: str = ''
    budget_battle_limit: int | None = None
    budget_stamina_limit: int | None = None
    on_no_stamina: str | None = None
    not_before: float = 0  # epoch seconds for a plan item waiting for personal breakthrough refresh
    progress_target: int | None = None  # confirmed count denominator, independent of requested times
    confirmed_challenge: dict[str, str | int | bool] | None = None
    run_parameters: TaskRunParameters | None = None
    game_maintenance: dict[str, Any] | None = None
    resume_checkpoint: dict[str, int] | None = None
    priority: int | None = None
    deadline_at: str = ''
    drained_for: str = ''
    runtime_hold_until: float = 0

    @property
    def manual_input_required(self) -> bool:
        details = (self.result or {}).get('details')
        return isinstance(details, dict) and details.get('manual_input_required') is True

    def to_dict(self) -> dict[str, Any]:
        state = vars(self)
        if (type(self) is not QueueItem or state.keys() != _QUEUE_ITEM_FIELDS
                or self.game_maintenance is not None or self.resume_checkpoint is not None):
            return asdict(self)
        # The remaining fields are immutable scalars. Recursively copy the payloads for callers.
        if (type(self.options) is dict and not self.options and self.result is None
                and self.confirmed_challenge is None and self.run_parameters is None):
            return {**state, 'options': {}}
        return {**state, **asdict(_QueueItemPayload(self.options, self.result, self.confirmed_challenge, self.run_parameters))}

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> QueueItem:
        raw_times = raw.get('times')
        times = int(raw_times) if raw_times is not None else None
        details = (raw.get('result') or {}).get('details') or {}
        target = raw.get('progress_target', details.get('target'))
        confirmed = raw.get('confirmed_challenge')
        saved = raw.get('run_parameters')
        run_parameters = None
        if isinstance(saved, dict) and isinstance(saved.get('options'), dict):
            count = saved.get('times')
            run_parameters = {'times': count if type(count) is int and count > 0 else None, 'options': dict(saved['options'])}
        retry_attempt = raw.get('schedule_retry_attempt', 0)
        not_before = raw.get('not_before', 0)
        if type(not_before) not in (float, int) or not math.isfinite(not_before) or not_before < 0:
            raise ValueError('invalid plan cooldown')
        if type(retry_attempt) is not int or not 0 <= retry_attempt <= MAX_SCHEDULE_RETRIES:
            retry_attempt = MAX_SCHEDULE_RETRIES
        raw_checkpoint = raw.get('resume_checkpoint')
        checkpoint = None
        if isinstance(raw_checkpoint, dict):
            checkpoint = {key: value for key, value in raw_checkpoint.items() if type(value) is int and value >= 0}
            if raw_checkpoint.get('soul_capacity_boundary') is True:
                checkpoint['soul_capacity_boundary'] = 1
        return cls(
            id=str(raw['id']),
            task=str(raw['task']),
            task_name=str(raw.get('task_name') or raw['task']),
            times=times,
            options=dict(raw.get('options') or {}),
            status=queue_outcome(str(raw.get('status') or 'pending'), raw.get('result')),
            completed=int(raw.get('completed') or 0),
            progress_target=int(target) if target is not None else None,
            result=raw.get('result'),
            error=str(raw.get('error') or ''),
            report_path=str(raw.get('report_path') or ''),
            created_at=str(raw.get('created_at') or ''),
            started_at=str(raw.get('started_at') or ''),
            finished_at=str(raw.get('finished_at') or ''),
            schedule_id=str(raw.get('schedule_id') or ''),
            attempt_id=str(raw.get('attempt_id') or ''),
            run_id=str(raw.get('run_id') or ''),
            occurrence_id=str(raw.get('occurrence_id') or ''),
            schedule_retry_attempt=retry_attempt,
            cut_in=raw.get('cut_in') is True,
            group_id=str(raw.get('group_id') or ''),
            group_name=str(raw.get('group_name') or ''),
            round=int(raw.get('round') or 0),
            rounds=int(raw.get('rounds') or 0),
            plan_index=int(raw.get('plan_index', -1)),
            account_id=account_id(raw['account_id']) if raw.get('account_id') else '',
            squad_id=str(raw.get('squad_id') or ''), squad_recovery=raw.get('squad_recovery') is True,
            not_before=not_before, refill_attempted=raw.get('refill_attempted') is True,
            cleanup_attempted=raw.get('cleanup_attempted') is True, resume_after_cleanup=str(raw.get('resume_after_cleanup') or ''),
            budget_stamina_limit=(raw['budget_stamina_limit'] if type(raw.get('budget_stamina_limit')) is int
                                  and raw['budget_stamina_limit'] >= 0 else None),
            budget_battle_limit=(raw['budget_battle_limit'] if type(raw.get('budget_battle_limit')) is int
                                 and raw['budget_battle_limit'] >= 0 else None),
            on_no_stamina=raw.get('on_no_stamina') if raw.get('on_no_stamina') in ('stop', 'skip_stamina_tasks', 'refill_from_stamina_box') else None,
            confirmed_challenge=dict(confirmed) if isinstance(confirmed, dict) else None,
            run_parameters=run_parameters,
            game_maintenance=dict(raw['game_maintenance']) if isinstance(raw.get('game_maintenance'), dict) else None,
            priority=raw['priority'] if type(raw.get('priority')) is int and 1 <= raw['priority'] <= 4 else None,
            deadline_at=str(raw.get('deadline_at') or ''), drained_for=str(raw.get('drained_for') or ''),
            runtime_hold_until=raw['runtime_hold_until'] if type(raw.get('runtime_hold_until')) in (int, float) else 0,
            resume_checkpoint=checkpoint,
        )


_QUEUE_ITEM_FIELDS = frozenset(member.name for member in fields(QueueItem))


@dataclass
class QueuePreset:
    id: str
    name: str
    items: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = ''
    rounds: int = 1          # how many times the whole list is run
    rest: bool = False       # random break every few rounds
    description: str = ''
    on_no_stamina: str | None = None
    on_task_failed: str | None = None
    max_stamina_budget: int | None = None

    def __post_init__(self):
        from .plans import validate_policy
        validate_policy(self.on_no_stamina, self.on_task_failed, self.max_stamina_budget)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> QueuePreset:
        return cls(
            id=str(raw['id']),
            name=str(raw['name']),
            items=[dict(item) for item in raw.get('items') or []],
            created_at=str(raw.get('created_at') or ''),
            rounds=max(1, int(raw.get('rounds') or 1)),
            rest=bool(raw.get('rest', False)),
            description=str(raw.get('description') or ''), on_no_stamina=raw.get('on_no_stamina'),
            on_task_failed=raw.get('on_task_failed'), max_stamina_budget=raw.get('max_stamina_budget'),
        )


@dataclass
class ScheduleRule:
    id: str
    name: str
    device_id: str
    kind: str = 'daily'
    time_hhmm: str = '08:00'
    weekdays: list[int] = field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    interval_minutes: int = 60
    run_at: str = ''
    target_type: str = 'task'
    target_key: str = ''
    account_id: str = ''
    times: int | None = None
    options: dict[str, Any] = field(default_factory=dict)
    auto_start: bool = True
    enabled: bool = True
    retry_limit: int = 0
    retry_delay_minutes: int = 5
    # Run at the due time inside whatever is running (at its next round boundary) instead of
    # after everything already in the queue.
    cut_in: bool = False
    last_run_at: str = ''
    next_run_at: str = ''
    missed_at: str = ''
    missed_reason: str = ''
    last_error: str = ''
    retry_revision: str = ''
    timezone: str = 'local'
    active_start: str = ''
    active_end: str = ''
    priority: int | None = None
    window_end_hhmm: str = ''
    deadline_minutes: int | None = None
    drain_minutes: int = 3
    jitter_minutes: int = 0  # stable random delay of 0..N minutes, never past the window end

    def to_dict(self, *, persisted: bool = False) -> dict[str, Any]:
        data = asdict(self)
        if not persisted:
            data['priority_is_default'] = self.priority is None
            data['priority'] = self.priority or arbitration.tier(self.target_key)
            del data['retry_revision']
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ScheduleRule:
        raw_times = raw.get('times')
        times = int(raw_times) if raw_times is not None else None
        weekdays = [int(day) for day in raw.get('weekdays', [0, 1, 2, 3, 4, 5, 6])]
        retry_limit = raw.get('retry_limit', 0)
        retry_delay = raw.get('retry_delay_minutes', 5)
        try:
            validate_schedule_retry_settings(retry_limit, retry_delay)
        except ValueError:
            retry_limit, retry_delay = 0, 5
        return cls(
            id=str(raw['id']),
            name=str(raw.get('name') or raw.get('target_key') or raw['id']),
            device_id=str(raw['device_id']),
            kind=str(raw.get('kind') or 'daily'), account_id=account_id(raw['account_id']) if raw.get('account_id') else '',
            time_hhmm=str(raw.get('time_hhmm') or '08:00'),
            weekdays=weekdays,
            timezone=str(raw.get('timezone') or 'local'),
            active_start=str(raw.get('active_start') or ''), active_end=str(raw.get('active_end') or ''),
            priority=raw.get('priority'), window_end_hhmm=raw.get('window_end_hhmm', ''),
            deadline_minutes=raw.get('deadline_minutes'), drain_minutes=raw.get('drain_minutes', 3),
            interval_minutes=int(raw.get('interval_minutes', 60)),
            run_at=str(raw.get('run_at') or ''),
            target_type=str(raw.get('target_type') or 'task'),
            target_key=str(raw.get('target_key') or ''),
            times=times,
            options=dict(raw.get('options') or {}),
            auto_start=bool(raw.get('auto_start', True)),
            enabled=bool(raw.get('enabled', True)),
            retry_limit=retry_limit,
            retry_delay_minutes=retry_delay,
            cut_in=bool(raw.get('cut_in', False)),
            jitter_minutes=jitter if type(jitter := raw.get('jitter_minutes', 0)) is int and 0 <= jitter <= 60 else 0,
            last_run_at=str(raw.get('last_run_at') or ''),
            next_run_at=str(raw.get('next_run_at') or ''),
            missed_at=str(raw.get('missed_at') or ''),
            missed_reason=str(raw.get('missed_reason') or ''),
            last_error=str(raw.get('last_error') or ''),
            retry_revision=str(raw.get('retry_revision') or ''),
        )


@dataclass
class DiscoveredAliasGroup:
    identity: str
    addresses: list[str]
    adb_path: str
    selected_address: str
    model: str = ''

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
