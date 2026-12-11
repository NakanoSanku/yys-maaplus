"""Run history aggregation from `.maaplus/runs/` and persisted queue results."""
from __future__ import annotations

from collections import Counter, deque
from collections.abc import Iterator
from contextlib import suppress
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re
from typing import Any
import threading

from .logs import DEVELOPER_LOG_FILE, MAX_ARCHIVED_LOGS
from .models import queue_outcome, read_json, write_json


_FAILURE_IMAGE_SUFFIXES = frozenset(('.png', '.jpg', '.jpeg', '.webp'))
_FAILURE_IMAGE_ROLES = ('last-frame', 'last-input', 'defeat', 'last-hit')
MAX_EVENT_BYTES = 1024 * 1024        # raw Maa notifications can contain much larger payloads
_TRACE_FIELDS = frozenset(('schema', 'run_id', 'sequence', 'timestamp', 'ts', 'event', 'task', 'level', 'message', 'key_log'))


def _duration_seconds(started_at: str, finished_at: str) -> int | None:
    if not started_at or not finished_at:
        return None
    try:
        start_norm = started_at[:-1] + '+00:00' if started_at.endswith('Z') else started_at
        end_norm = finished_at[:-1] + '+00:00' if finished_at.endswith('Z') else finished_at
        start_dt = datetime.fromisoformat(start_norm)
        end_dt = datetime.fromisoformat(end_norm)
        if start_dt.tzinfo is None:
            start_dt = start_dt.astimezone()
        if end_dt.tzinfo is None:
            end_dt = end_dt.astimezone()
        delta = (end_dt - start_dt).total_seconds()
    except ValueError:
        return None
    if delta <= 0:
        return None
    return max(1, round(delta))


def _runs_root(workspace_dir: Path) -> Path:
    root = (workspace_dir / '.maaplus/runs').resolve()
    if not root.is_relative_to(workspace_dir.resolve()):
        raise ValueError('Run directory escapes project')
    return root


def resolve_run_directory(workspace_dir: Path, run_id: str) -> Path | None:
    if not re.fullmatch(r'[0-9a-fA-F]{8,64}', run_id or ''):
        return None
    root = _runs_root(workspace_dir)
    candidate = (root / run_id).resolve()
    if candidate.parent == root and candidate.name == run_id and candidate.is_dir():
        return candidate
    return None


@dataclass(frozen=True, slots=True)
class FailureImage:
    index: int
    path: Path

    @property
    def roles(self) -> tuple[str, ...]:
        return tuple(role for role in _FAILURE_IMAGE_ROLES if f'-{role}-' in self.path.name)


def _failure_images(workspace_dir: Path, run_id: str, report_id: str,
                    image_index: int | None = None) -> Iterator[FailureImage]:
    directory = resolve_run_directory(workspace_dir, run_id)
    if directory is None or not report_id or report_id in ('.', '..') or any(c in report_id for c in '/\\:\0'):
        return
    report = directory / 'failures' / report_id
    if not report.is_dir():
        report = directory / 'skips' / report_id
    manifest = report / 'summary.json'
    if manifest.resolve() != manifest or not manifest.is_file():
        return
    try:
        summary = read_json(manifest, {})
    except (OSError, ValueError):
        return
    if not isinstance(summary, dict) or summary.get('run_id') != run_id:
        return
    paths = summary.get('debug_paths')
    if not isinstance(paths, list):
        return
    if image_index is not None and not 0 <= image_index < len(paths):
        return
    indices = range(len(paths) - 1, -1, -1) if image_index is None else (image_index,)
    for index in indices:
        raw = paths[index]
        if not isinstance(raw, str):
            continue
        name = raw.replace('\\', '/').rsplit('/', 1)[-1]
        if any(c in name for c in ':\0'):
            continue
        image = report / 'images' / name
        if image.suffix.lower() not in _FAILURE_IMAGE_SUFFIXES:
            continue
        if image.resolve() != image or not image.is_file():
            continue
        yield FailureImage(index, image)


def resolve_failure_image(workspace_dir: Path, run_id: str, report_id: str,
                          image_index: int | None = None) -> Path | None:
    """Resolve a manifest index, or prefer the final screenshot for existing callers."""
    images = _failure_images(workspace_dir, run_id, report_id, image_index)
    first = next(images, None)
    if first is None or image_index is not None or 'last-frame' in first.roles:
        return first.path if first else None
    return next((image.path for image in images if 'last-frame' in image.roles), first.path)


def list_failure_images(workspace_dir: Path, run_id: str, report_id: str) -> list[FailureImage]:
    images = []
    seen = set()
    for image in _failure_images(workspace_dir, run_id, report_id):
        if image.path not in seen:
            images.append(image)
            seen.add(image.path)
    return sorted(images, key=lambda image: 'last-frame' not in image.roles)


_PARSE_CACHE_LOCK = threading.Lock()
_PARSE_CACHE: dict[str, tuple[int, int, dict[str, Any]]] = {}
_PARSE_CACHE_MAX = 2048


def _parse_run_jsonl(path: Path) -> dict[str, Any]:
    """Cached by (mtime, size): run.jsonl files reach 100+ MB in live-check runs and finished runs
    never change, so re-parsing ~450 MB on every timeline/history request took 4-7 s."""
    try:
        stat = path.stat()
    except OSError:
        return _parse_run_jsonl_uncached(path)
    key = str(path)
    with _PARSE_CACHE_LOCK:
        hit = _PARSE_CACHE.get(key)
    if hit is not None and hit[0] == stat.st_mtime_ns and hit[1] == stat.st_size:
        return {**hit[2], 'counts': dict(hit[2].get('counts') or {})}
    info = _parse_run_jsonl_uncached(path)
    with _PARSE_CACHE_LOCK:
        if len(_PARSE_CACHE) >= _PARSE_CACHE_MAX:
            _PARSE_CACHE.pop(next(iter(_PARSE_CACHE)))
        _PARSE_CACHE[key] = (stat.st_mtime_ns, stat.st_size, info)
    return {**info, 'counts': dict(info.get('counts') or {})}


def trace_rows(path: Path, *, skip_notifications: bool = False):
    with path.open('rb') as handle:
        while raw := handle.readline(MAX_EVENT_BYTES + 1):
            if len(raw) > MAX_EVENT_BYTES:
                while raw and not raw.endswith(b'\n'):
                    raw = handle.readline(MAX_EVENT_BYTES)
                continue
            if skip_notifications and (b'"event": "maa.' in raw[:200] or b'"event":"maa.' in raw[:200]):
                continue
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            if isinstance(row, dict) and isinstance(row.get('event'), str):
                yield row


def trace_steps(path: Path):
    """Yield recorded key steps or project legacy traces through the live narrator."""
    from ..narration import StepNarrator

    stamp = ''
    now = 0.0
    emitted = []
    recorded = False

    def emit(**step):
        emitted.append({'ts': stamp, **step})

    narrator = StepNarrator(emit, clock=lambda: now)
    for row in trace_rows(path, skip_notifications=True):
        event = row.pop('event')
        stamp = str(row.get('timestamp') or row.get('ts') or '')
        if row.get('key_log') and isinstance(row.get('message'), str):
            recorded = True
            yield True, {
                'ts': stamp, 'event': event, 'task': str(row.get('task') or ''),
                'level': str(row.get('level') or 'INFO'), 'message': row['message'],
                'fields': {key: value for key, value in row.items() if key not in _TRACE_FIELDS},
            }
        elif not recorded:
            try:
                now = datetime.fromisoformat(stamp).timestamp()
            except (ValueError, OverflowError, OSError):
                continue
            narrator.feed(event, row)
            for entry in emitted:
                yield False, entry
            emitted.clear()


def load_archived_run_logs(workspace_dir: Path, device_id: str, run_id: str) -> list[dict[str, Any]]:
    directory = resolve_run_directory(workspace_dir, run_id)
    if directory is None:
        return []
    archive = directory / DEVELOPER_LOG_FILE
    if not archive.exists():
        archive = directory / 'developer-log.json'
    if archive.resolve() == archive:
        with suppress(OSError, ValueError):
            if archive.suffix == '.gz':
                with gzip.open(archive, 'rt', encoding='utf-8') as handle:
                    saved = json.load(handle)
            else:
                saved = read_json(archive, [])
            if isinstance(saved, list):
                structured = [entry for entry in saved[-MAX_ARCHIVED_LOGS:]
                              if isinstance(entry, dict) and entry.get('device_id') == device_id
                              and entry.get('run_id') == run_id and type(entry.get('seq')) is int
                              and isinstance(entry.get('fields'), dict)
                              and all(isinstance(entry.get(key), str) for key in (
                                  'ts', 'level', 'logger', 'task', 'message', 'kind', 'event',
                              ))]
                if structured:
                    return structured
    trace = directory / 'run.jsonl'
    if trace.resolve() != trace or not trace.is_file():
        return []
    entries = deque(maxlen=MAX_ARCHIVED_LOGS)
    recorded = False
    with suppress(FileNotFoundError):  # maintenance may remove the run between lookup and open
        for sequence, (official, step) in enumerate(trace_steps(trace), 1):
            if official and not recorded:
                entries.clear()
                recorded = True
            entries.append({**step, 'seq': sequence, 'device_id': device_id, 'run_id': run_id,
                            'logger': 'yys.step', 'kind': 'step', 'level': step['level'].upper()})
    return list(entries)


def _parse_run_jsonl_uncached(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        'task': '',
        'outcome': 'unknown',
        'counts': {},
        'started_at': '',
        'finished_at': '',
        'error': '',
        'reason': '',
    }
    key_terminal = False
    with suppress(OSError):
        for evt in trace_rows(path):
            event_name = str(evt.get('event') or '')
            ts = str(evt.get('ts') or evt.get('timestamp') or '')
            if ts and not info['started_at']:
                info['started_at'] = ts
            task = str(evt.get('task') or '')
            if task:
                if not info['task']:
                    info['task'] = task
                elif task != info['task']:
                    continue
            if event_name == 'logic.step' and evt.get('soul_capacity_paused') is True:
                info['soul_capacity_paused'] = True
            if ts:
                info['finished_at'] = ts
            if evt.get('completed') is not None:
                info['counts']['completed'] = evt['completed']
            if event_name == 'task.tick' and evt.get('result') == 'DONE':
                event_name = 'task.done'
            if event_name in ('task.done', 'task.fail', 'task.failed', 'task.cancelled', 'task.skipped'):
                if evt.get('retry_scheduled') or (key_terminal and not evt.get('key_log')):
                    continue
                key_terminal = bool(evt.get('key_log'))
                info['outcome'] = 'failed' if event_name == 'task.fail' else event_name.split('.', 1)[1]
                info['reason'] = str(evt.get('reason') or evt.get('error') or '')
                info['error'] = info['reason'] if info['outcome'] == 'failed' else ''
    if info['outcome'] == 'unknown' and info['started_at']:
        info['outcome'] = 'recorded'
    return info


def _collect_failures(run_dir: Path, report_dir: Path | None = None) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    report_dirs = sorted(p for name in ('failures', 'skips') if (run_dir / name).is_dir()
                         for p in (run_dir / name).iterdir() if p.is_dir() and p.resolve().is_relative_to(run_dir.resolve()))
    for entry in report_dirs:
        if report_dir is not None and entry != report_dir:
            continue
        if any(not (entry / name).resolve().is_relative_to(run_dir.resolve())
               for name in ('summary.json', 'summary.md', 'traceback.txt')):
            continue
        summary_json = read_json(entry / 'summary.json', {})
        summary_md = ''
        traceback_text = ''
        if (entry / 'summary.md').is_file():
            summary_md = (entry / 'summary.md').read_text(encoding='utf-8', errors='replace')[:8000]
        if (entry / 'traceback.txt').is_file():
            traceback_text = (entry / 'traceback.txt').read_text(encoding='utf-8', errors='replace')[:8000]
        images: list[str] = []
        for candidate in sorted(entry.rglob('*')):
            if candidate.is_file() and candidate.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}:
                images.append(candidate.relative_to(run_dir).as_posix())
        reports.append({
            'id': entry.name,
            'report_dir': str(entry),
            'summary': summary_json,
            'summary_md': summary_md,
            'traceback': traceback_text,
            'images': images,
        })
    run_images_dir = run_dir / 'images'
    # Only a lone legacy report without its own evidence can borrow run-level pictures.
    if (len(report_dirs) == 1 and reports and not reports[0]['images']
            and isinstance(reports[0]['summary'], dict) and 'debug_paths' not in reports[0]['summary']
            and not (report_dirs[0] / 'evidence.jsonl').is_file()
            and run_images_dir.is_dir()):
        reports[0]['images'] = [
            p.relative_to(run_dir).as_posix()
            for p in sorted(run_images_dir.rglob('*'))
            if p.is_file() and p.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}
        ]
    return reports


def load_queue_history(workspace_dir, *, device_id='', since=None, run_id=None):
    from .history_index import queues
    return queues(workspace_dir, device=device_id, since=since, run_id=run_id)


def append_queue_history(workspace_dir, entry):
    from .history_index import connection, put
    with connection(workspace_dir) as db:
        put(db, 'queue', entry)


def _queue_summary(q_item, runs_root, shared_count, include_failures):
    report_path = str(q_item.get('report_path') or '')
    failure_reports: list[dict[str, Any]] = []
    run_dir = None
    report_dir = None
    queue_run_id = str(q_item.get('run_id') or '')
    if queue_run_id and Path(queue_run_id).name == queue_run_id:
        candidate = (runs_root / queue_run_id).resolve()
        if candidate.parent == runs_root and candidate.is_dir():
            run_dir = candidate
    if report_path:
        path = Path(report_path).resolve()
        if path.name == 'summary.md':
            path = path.parent
        candidate = path.parent.parent if path.parent.name in ('failures', 'skips') else path
        if path.is_dir() and candidate.parent == runs_root and run_dir in (None, candidate):
            run_dir = candidate
            report_dir = path if path != run_dir else None
    if run_dir:
        if include_failures and (report_dir or q_item.get('status') == 'failed'):
            failure_reports = _collect_failures(run_dir, report_dir)
            if not report_dir:
                # Older queues have only a run_id. Cut-in tasks share it with the foreground task.
                own = [f for f in failure_reports if f['summary'].get('task') == q_item.get('task_name')]
                if own or len(failure_reports) != 1 or shared_count > 1:
                    failure_reports = own
                if failure_reports and not report_path:
                    summary = Path(failure_reports[-1]['report_dir']) / 'summary.md'
                    if summary.is_file():
                        report_path = str(summary)
    started_at = str(q_item.get('started_at') or '')
    finished_at = str(q_item.get('finished_at') or '')
    result = q_item.get('result')
    reason = result.get('reason', '') if isinstance(result, dict) else ''
    return {
        'id': q_item.get('id') or '',
        'source': 'queue',
        'run_id': run_dir.name if run_dir else '',
        'device_id': q_item.get('device_id') or '',
        'device_name': q_item.get('device_name') or '',
        'task': q_item.get('task') or '',
        'task_name': q_item.get('task_name') or q_item.get('task') or '',
        'outcome': queue_outcome(q_item.get('status') or '', result),
        'completed': q_item.get('completed') or 0,
        'times': q_item.get('times'),
        'result': result,
        'error': q_item.get('error') or '',
        'reason': q_item.get('error') or reason,
        'report_path': report_path,
        'schedule_id': q_item.get('schedule_id') or '',
        'started_at': started_at,
        'finished_at': finished_at,
        'duration_seconds': _duration_seconds(started_at, finished_at),
        'timestamp': finished_at or started_at or q_item.get('created_at') or '',
        'failures': failure_reports,
    }


def _run_summary(run_dir):
    if not (run_dir / 'run.jsonl').resolve().is_relative_to(run_dir.resolve()):
        return None
    parsed = _parse_run_jsonl(run_dir / 'run.jsonl')
    if parsed.get('soul_capacity_paused'):
        return None
    failures = _collect_failures(run_dir)
    if failures and parsed['outcome'] in ('unknown', 'recorded'):
        parsed['outcome'] = 'skipped' if all(f['summary'].get('status') == 'skipped' for f in failures) else 'failed'
    anomalies = []
    device_id = ''
    profile = run_dir / 'profile.json'
    if profile.is_file() and profile.resolve().parent == run_dir.resolve():
        with suppress(OSError, ValueError, AttributeError):
            report = read_json(profile, {})
            rows = report.get('anomalies')
            anomalies = rows if isinstance(rows, list) else []
            owner = report.get('device_id')
            if isinstance(owner, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,80}', owner):
                device_id = owner
    mtime_iso = datetime.fromtimestamp(run_dir.stat().st_mtime, tz=timezone.utc).astimezone().isoformat(timespec='seconds')
    return {
        'id': f'run-{run_dir.name}',
        'source': 'run_dir',
        'anomalies': anomalies,
        'run_id': run_dir.name,
        'device_id': device_id,
        'device_name': '',
        'task': parsed['task'] or run_dir.name,
        'task_name': parsed['task'] or run_dir.name,
        'outcome': parsed['outcome'],
        'completed': parsed['counts'].get('completed', 0),
        'times': None,
        'result': None,
        'error': parsed['error'],
        'reason': parsed['reason'],
        'report_path': failures[0]['report_dir'] if failures else '',
        'schedule_id': '',
        'started_at': parsed['started_at'],
        'finished_at': parsed['finished_at'],
        'duration_seconds': _duration_seconds(parsed['started_at'], parsed['finished_at']),
        'timestamp': parsed['finished_at'] or parsed['started_at'] or mtime_iso,
        'failures': failures,
    }


def refresh_run_index(run_dir):
    """Update an already-discovered trace when its final event and evidence have landed."""
    from .history_index import connection, put
    run_dir = Path(run_dir).resolve()
    if run_dir.parent.name != 'runs' or run_dir.parent.parent.name != '.maaplus':
        return
    entry = _run_summary(run_dir)
    with connection(run_dir.parents[2]) as db:
        if entry:
            put(db, 'run_dir', entry)
        else:
            db.execute("DELETE FROM records WHERE source='run_dir' AND run_id=?", (run_dir.name,))


def initialize_history_index(workspace_dir):
    from .history_index import connection, seed_runs
    with connection(workspace_dir, verify=True) as db:
        seed_runs(db, _runs_root(workspace_dir), _run_summary)


def scan_run_history(workspace_dir, *, limit=100, offset=0, include_failures=True, task='', device_id=''):
    from .history_index import connection, seed_runs, select
    runs_root = _runs_root(workspace_dir)
    task_names = ()
    if task:
        from ..tasks import TASK_NAME_ALIASES, find_task
        try:
            spec = find_task(task)
            task_names = {spec.key, spec.name} | {alias for alias, key in TASK_NAME_ALIASES.items() if key == spec.key}
        except ValueError:
            task_names = {task}
    with connection(workspace_dir) as db:
        seed_runs(db, runs_root, _run_summary)
        rows = select(db, task_names, device_id, limit, offset)
    records = []
    for source, record, count in rows:
        if source == 'queue':
            record = _queue_summary(record, runs_root, count, include_failures)
        elif not include_failures:
            record['failures'] = []
        records.append(record)
    return records
