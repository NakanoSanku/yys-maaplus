"""Run history aggregation from `.maaplus/runs/` and persisted queue results."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import threading

from ..bootstrap import ROOT
from .models import read_json, write_json


ALLOWED_ASSET_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp', '.txt', '.md', '.json'}
_HISTORY_LOCK = threading.Lock()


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


def _run_roots(workspace_dir: Path) -> list[Path]:
    primary = (workspace_dir / '.maaplus/runs').resolve()
    if not primary.is_relative_to(workspace_dir.resolve()):
        raise ValueError('Run directory escapes project')
    return [primary]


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


def _parse_run_jsonl_uncached(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        'task': '',
        'outcome': 'unknown',
        'counts': {},
        'started_at': '',
        'finished_at': '',
        'error': '',
    }
    if not path.is_file():
        return info
    try:
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return info
    for raw_line in lines:
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        try:
            evt = json.loads(raw_line)
        except json.JSONDecodeError:
            continue
        event_name = str(evt.get('event') or '')
        ts = str(evt.get('ts') or evt.get('timestamp') or '')
        if ts and not info['started_at']:
            info['started_at'] = ts
        if ts:
            info['finished_at'] = ts
        if evt.get('task') and not info['task']:
            info['task'] = str(evt['task'])
        if 'completed' in evt:
            info['counts']['completed'] = evt['completed']
        if event_name == 'task.done' or (event_name == 'task.tick' and evt.get('result') == 'DONE'):
            info['outcome'] = 'done'
        elif event_name in ('task.fail', 'task.failed'):
            info['outcome'] = 'failed'
            info['error'] = str(evt.get('reason') or evt.get('error') or info['error'])
        elif event_name in ('task.cancelled', 'task.skipped'):
            info['outcome'] = event_name.split('.', 1)[1]
    if info['outcome'] == 'unknown' and info['started_at']:
        info['outcome'] = 'recorded'
    return info


def _collect_failures(run_dir: Path) -> list[dict[str, Any]]:
    failures_dir = run_dir / 'failures'
    if not failures_dir.is_dir():
        return []
    reports: list[dict[str, Any]] = []
    for entry in sorted(failures_dir.iterdir()):
        if not entry.is_dir() or not entry.resolve().is_relative_to(run_dir.resolve()):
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
    if reports and run_images_dir.is_dir():
        extra_images = [
            p.relative_to(run_dir).as_posix()
            for p in sorted(run_images_dir.rglob('*'))
            if p.is_file() and p.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}
        ]
        if extra_images:
            seen = set(reports[0]['images'])
            for img in extra_images:
                if img not in seen:
                    reports[0]['images'].append(img)
    return reports


def load_queue_history(workspace_dir: Path) -> list[dict[str, Any]]:
    path = workspace_dir / '.maaplus/console/history.json'
    raw = read_json(path, {'items': []})
    return [dict(item) for item in raw.get('items') or []]


def append_queue_history(workspace_dir: Path, entry: dict[str, Any], *, max_items: int = 500) -> None:
    path = workspace_dir / '.maaplus/console/history.json'
    with _HISTORY_LOCK:
        items = load_queue_history(workspace_dir)
        items = [item for item in items if item.get('id') != entry.get('id')]
        items.insert(0, entry)
        write_json(path, {'items': items[:max_items]})


def scan_run_history(workspace_dir: Path, *, limit: int | None = 100,
                     include_failures: bool = True, task: str = '', device_id: str = '') -> list[dict[str, Any]]:
    """Combine persisted console queue runs with `.maaplus/runs/` trace reports."""
    records: list[dict[str, Any]] = []
    seen_run_dirs: set[str] = set()

    for q_item in load_queue_history(workspace_dir):
        report_path = str(q_item.get('report_path') or '')
        failure_reports: list[dict[str, Any]] = []
        run_id = ''
        queue_run_id = str(q_item.get('run_id') or '')
        if queue_run_id and Path(queue_run_id).name == queue_run_id:
            for root in _run_roots(workspace_dir):
                run_dir = (root / queue_run_id).resolve()
                if run_dir.parent == root and run_dir.is_dir():
                    run_id = queue_run_id
                    seen_run_dirs.add(str(run_dir))
                    failure_reports = _collect_failures(run_dir) if include_failures else []
        if report_path:
            rp = Path(report_path)
            if rp.is_dir():
                run_dir = rp.parent.parent if rp.parent.name == 'failures' else rp
                if run_dir.is_dir() and any(run_dir.resolve().is_relative_to(root) for root in _run_roots(workspace_dir)):
                    seen_run_dirs.add(str(run_dir.resolve()))
                    run_id = run_dir.name
                    failure_reports = _collect_failures(run_dir) if include_failures else []
        started_at = str(q_item.get('started_at') or '')
        finished_at = str(q_item.get('finished_at') or '')
        records.append({
            'id': q_item.get('id') or '',
            'source': 'queue',
            'run_id': run_id,
            'device_id': q_item.get('device_id') or '',
            'device_name': q_item.get('device_name') or '',
            'task': q_item.get('task') or '',
            'task_name': q_item.get('task_name') or q_item.get('task') or '',
            'outcome': q_item.get('status') or '',
            'completed': q_item.get('completed') or 0,
            'times': q_item.get('times'),
            'result': q_item.get('result'),
            'error': q_item.get('error') or '',
            'report_path': report_path,
            'schedule_id': q_item.get('schedule_id') or '',
            'started_at': started_at,
            'finished_at': finished_at,
            'duration_seconds': _duration_seconds(started_at, finished_at),
            'timestamp': finished_at or started_at or q_item.get('created_at') or '',
            'failures': failure_reports,
        })

    for runs_root in _run_roots(workspace_dir):
        if not runs_root.is_dir():
            continue
        for run_dir in sorted(runs_root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if not run_dir.is_dir() or not run_dir.resolve().is_relative_to(runs_root):
                continue
            if not (run_dir / 'run.jsonl').resolve().is_relative_to(run_dir.resolve()):
                continue
            resolved = str(run_dir.resolve())
            if resolved in seen_run_dirs:
                continue
            seen_run_dirs.add(resolved)
            parsed = _parse_run_jsonl(run_dir / 'run.jsonl')
            failures = _collect_failures(run_dir) if include_failures else []
            if failures and parsed['outcome'] in ('unknown', 'recorded'):
                parsed['outcome'] = 'failed'
            mtime_iso = datetime.fromtimestamp(run_dir.stat().st_mtime, tz=timezone.utc).astimezone().isoformat(timespec='seconds')
            records.append({
                'id': f'run-{run_dir.name}',
                'source': 'run_dir',
                'run_id': run_dir.name,
                'device_id': '',
                'device_name': '',
                'task': parsed['task'] or run_dir.name,
                'task_name': parsed['task'] or run_dir.name,
                'outcome': parsed['outcome'],
                'completed': parsed['counts'].get('completed', 0),
                'times': None,
                'result': None,
                'error': parsed['error'],
                'report_path': failures[0]['report_dir'] if failures else '',
                'schedule_id': '',
                'started_at': parsed['started_at'],
                'finished_at': parsed['finished_at'],
                'duration_seconds': _duration_seconds(parsed['started_at'], parsed['finished_at']),
                'timestamp': parsed['finished_at'] or parsed['started_at'] or mtime_iso,
                'failures': failures,
            })

    if task:
        from ..tasks import find_task
        try:
            spec = find_task(task)
            task_names = {spec.key, spec.name}
        except ValueError:
            task_names = {task}
        records = [item for item in records if item['task'] in task_names]
    if device_id and device_id != 'all':
        # Unassigned CLI traces remain visible, as in the existing detail view.
        records = [item for item in records if not item['device_id'] or item['device_id'] == device_id]

    def timestamp(item):
        try:
            return datetime.fromisoformat(str(item.get('timestamp') or '')).timestamp()
        except (ValueError, OverflowError, OSError):
            return float('-inf')
    records.sort(key=timestamp, reverse=True)
    return records[:limit]


def resolve_failure_asset(workspace_dir: Path, run_id: str, rel_path: str) -> Path:
    """Safely resolve a screenshot or report file strictly inside `<runs_root>/<run_id>`."""
    clean_run_id = Path(run_id).name
    if not clean_run_id or clean_run_id != run_id or clean_run_id in ('.', '..'):
        raise ValueError('Invalid run_id')
    for runs_root in _run_roots(workspace_dir):
        run_dir = (runs_root / clean_run_id).resolve()
        if not run_dir.is_relative_to(runs_root):
            raise ValueError('Run directory escapes project')
        if not run_dir.is_dir():
            continue
        candidate = (run_dir / rel_path).resolve()
        if not candidate.is_relative_to(run_dir):
            raise ValueError('Path escapes run directory')
        if candidate.suffix.lower() not in ALLOWED_ASSET_SUFFIXES:
            raise ValueError('Unsupported asset file type')
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f'Asset not found: {run_id}/{rel_path}')
