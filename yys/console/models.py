"""Shared console dataclasses, state constants, and atomic JSON helpers."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import shutil
from time import sleep
from typing import Any, TypedDict
import uuid

logger = logging.getLogger(__name__)

QUEUE_STATUSES = (
    'pending',
    'running',
    'paused',
    'done',
    'failed',
    'cancelled',
    'skipped',
)

TERMINAL_QUEUE_STATUSES = {'done', 'failed', 'cancelled', 'skipped'}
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


def _atomic_file(path: Path, write) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f'.{path.name}.{uuid.uuid4().hex[:8]}.tmp')
    try:
        write(tmp_path)
        # An open file handle can briefly prevent an atomic replace on Windows.
        for delay in (0.01, 0.05, 0.10):
            try:
                os.replace(tmp_path, path)
                return
            except PermissionError as error:
                if getattr(error, 'winerror', None) not in (5, 32):
                    raise
                sleep(delay)
        os.replace(tmp_path, path)
    except OSError:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_text(path: Path, text: str) -> None:
    """Replace path with text in one step; readers never see a partial file."""
    _atomic_file(path, lambda tmp: tmp.write_text(text, encoding='utf-8', newline='\n'))


def atomic_copy_file(source: Path, target: Path) -> None:
    """Restore a file without changing its bytes, even if it is damaged."""
    _atomic_file(target, lambda tmp: shutil.copyfile(source, tmp))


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
    # Loop the queue: each finished task goes back to the end of the queue.
    queue_loop: bool = False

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
            queue_loop=raw.get('queue_loop') is True,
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
    progress_target: int | None = None  # confirmed count denominator, independent of requested times
    confirmed_challenge: dict[str, str | int | bool] | None = None
    run_parameters: TaskRunParameters | None = None

    @property
    def manual_input_required(self) -> bool:
        details = (self.result or {}).get('details')
        return isinstance(details, dict) and details.get('manual_input_required') is True

    def to_dict(self) -> dict[str, Any]:
        state = vars(self)
        if type(self) is not QueueItem or state.keys() != _QUEUE_ITEM_FIELDS:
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
        if type(retry_attempt) is not int or not 0 <= retry_attempt <= MAX_SCHEDULE_RETRIES:
            retry_attempt = MAX_SCHEDULE_RETRIES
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
            confirmed_challenge=dict(confirmed) if isinstance(confirmed, dict) else None,
            run_parameters=run_parameters,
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
            description=str(raw.get('description') or ''),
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

    def to_dict(self, *, persisted: bool = False) -> dict[str, Any]:
        data = asdict(self)
        if not persisted:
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
            kind=str(raw.get('kind') or 'daily'),
            time_hhmm=str(raw.get('time_hhmm') or '08:00'),
            weekdays=weekdays,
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
