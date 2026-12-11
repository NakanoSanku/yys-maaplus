"""One-click problem report: a single zip with what a developer needs to diagnose a run.

Nothing is sent anywhere by this module. The console builds the zip locally, the browser
downloads it and opens the user's own mail program addressed to the developer; the user
attaches the file and presses send, so they see exactly what leaves their machine.
"""
from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import Any
from uuid import uuid4
import zipfile

from .history import resolve_run_directory, trace_steps
from .logs import DEVELOPER_LOG_FILE

FEEDBACK_EMAIL = os.environ.get('YYS_FEEDBACK_EMAIL', 'KateTseng.dev@gmail.com')
MAX_BYTES = 20 * 1024 * 1024          # most mail providers refuse attachments over 25 MB
MAX_TRACE_BYTES = 60 * 1024 * 1024    # run.jsonl is text and shrinks ~15x; skip only absurd ones
MAX_STEPS_BYTES = 256 * 1024          # keep the most recent decisions and terminal reason
FILENAME = re.compile(r'yys-feedback-[0-9]{8}-[0-9]{6}(?:-[0-9a-f]{32})?\.zip')
CONSOLE_STATE = ('queues.json', 'queue-progress.json', 'schedules.json')
MAX_IMAGES_PER_FAILURE = 8            # frames are ~100 ms apart; the last few show where it stuck


def feedback_dir(workspace_dir: Path) -> Path:
    return Path(workspace_dir) / '.maaplus/feedback'


def resolve_feedback_file(workspace_dir: Path, filename: str) -> Path:
    if not FILENAME.fullmatch(filename or ''):
        raise KeyError('feedback file not found')
    path = feedback_dir(workspace_dir) / filename
    if not path.is_file():
        raise KeyError('feedback file not found')
    return path


@contextmanager
def _new_bundle(directory: Path, moment: datetime):
    directory.mkdir(parents=True, exist_ok=True)
    while True:
        target = directory / f'yys-feedback-{moment:%Y%m%d-%H%M%S}-{uuid4().hex}.zip'
        staging = target.with_suffix('.part')
        try:
            handle = staging.open('xb')
        except FileExistsError:
            continue
        if not target.exists():
            break
        handle.close()
        staging.unlink()
    try:
        with handle, zipfile.ZipFile(handle, 'w', zipfile.ZIP_DEFLATED) as bundle:
            yield target, bundle
        staging.replace(target)
    except BaseException:
        staging.unlink(missing_ok=True)
        raise


def _git_commit(root: Path) -> str:
    try:
        done = subprocess.run(['git', 'log', '-1', '--format=%h %ad %s', '--date=short'], cwd=root,
                              capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=5)
        return done.stdout.strip() if done.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def _versions(project_root: Path) -> list[str]:
    lines = [f'python: {sys.version.split()[0]}', f'system: {platform.platform()}']
    try:
        from importlib.metadata import version
        for package in ('yys-maaplus', 'maaplus', 'maafw'):
            try:
                lines.append(f'{package}: {version(package)}')
            except Exception:
                pass
    except ImportError:
        pass
    commit = _git_commit(project_root)
    if commit:
        lines.append(f'commit: {commit}')
    return lines


def steps_from_trace(trace: Path, *, max_bytes: int = MAX_STEPS_BYTES) -> str:
    """Stream key records or project legacy raw events, retaining a bounded UTF-8 tail."""
    omitted = '（部分步骤已省略）\n'.encode()
    limit = max_bytes - len(omitted)
    if limit < 4:
        return ''
    lines = deque()
    size = 0
    truncated = False
    key_log = False

    def append(*, ts, level, task, message, **_):
        nonlocal size, truncated
        line = f'{ts} {level:<7} [{task}] {message}\n'.encode('utf-8', errors='replace')
        if len(line) > limit:
            line = line[:limit - 4].decode('utf-8', errors='ignore').encode() + b'...\n'
            truncated = True
        while size + len(line) > limit:
            size -= len(lines.popleft())
            truncated = True
        lines.append(line)
        size += len(line)

    for recorded, entry in trace_steps(trace):
        if recorded and not key_log:
            lines.clear()  # verbose traces carry both the raw events and their key projection
            size, truncated, key_log = 0, False, True
        append(**entry)
    return ((omitted if truncated else b'') + b''.join(lines)).decode('utf-8')


def build_feedback(service, device_id: str, description: str = '', *, now: datetime | None = None) -> dict[str, Any]:
    device = service._ensure_device(device_id)
    workspace = Path(service.workspace_dir)
    moment = now or datetime.now().astimezone()

    history = service.list_history(limit=8, device_id=device_id)
    wanted: list[str] = []
    for item in history:                     # the most recent run, and the most recent failed one
        run_id = str(item.get('run_id') or '')
        if run_id and run_id not in wanted and (not wanted or item.get('outcome') == 'failed'):
            wanted.append(run_id)
        if len(wanted) == 2:
            break

    skipped: list[str] = []
    budget = MAX_BYTES
    with _new_bundle(feedback_dir(workspace), moment) as (target, bundle):
        def add(path: Path, name: str, *, cost: int | None = None) -> None:
            nonlocal budget
            try:
                size = path.stat().st_size if cost is None else cost
                if size > budget:
                    skipped.append(f'{name} ({path.stat().st_size // 1024} KB)')
                    return
                bundle.write(path, name)
                budget -= size
            except OSError as error:
                skipped.append(f'{name} ({error})')

        bundle.writestr('console-log.txt', service.log_store.export_text(device_id))
        try:
            config_path = service._config_path_for(device_id=device_id)
            if config_path.is_file():
                add(config_path, f'config/{config_path.name}')
        except (ValueError, OSError, KeyError):
            pass
        from .history import load_queue_history
        selected = load_queue_history(workspace, device_id=device_id)
        bundle.writestr('console/history.json', json.dumps({'items': selected}, ensure_ascii=False))
        for name in CONSOLE_STATE:
            path = workspace / '.maaplus/console' / name
            if path.is_file():
                add(path, f'console/{name}')
        for run_id in wanted:
            run_dir = resolve_run_directory(workspace, run_id)
            if run_dir is None:
                continue
            profile = run_dir / 'profile.json'
            if profile.is_file() and profile.resolve().parent == run_dir.resolve():
                add(profile, f'runs/{run_id}/profile.json')
            developer_log = run_dir / DEVELOPER_LOG_FILE
            if not developer_log.is_file():
                developer_log = run_dir / 'developer-log.json'
            if developer_log.resolve() == developer_log and developer_log.is_file():
                add(developer_log, f'runs/{run_id}/{developer_log.name}')
            trace = run_dir / 'run.jsonl'
            if trace.is_file():
                summary_name = f'runs/{run_id}/steps.txt'
                try:
                    steps = steps_from_trace(trace, max_bytes=min(budget, MAX_STEPS_BYTES)).encode()
                    if steps:
                        bundle.writestr(summary_name, steps)
                        budget -= len(steps)
                except OSError as error:
                    skipped.append(f'{summary_name} ({error})')
                if trace.stat().st_size > MAX_TRACE_BYTES:
                    skipped.append(f'runs/{run_id}/run.jsonl ({trace.stat().st_size // 1024} KB)')
                else:
                    add(trace, f'runs/{run_id}/run.jsonl', cost=trace.stat().st_size // 10)
            for section in ('failures', 'skips'):
                failures = run_dir / section
                if failures.is_dir():
                    for report in sorted(p for p in failures.iterdir() if p.is_dir()):
                        files = [p for p in report.rglob('*') if p.is_file()]
                        images = sorted((p for p in files if p.suffix.lower() in ('.png', '.webp', '.jpg', '.jpeg')), key=lambda p: p.name)
                        keep = set(images[-MAX_IMAGES_PER_FAILURE:])
                        if len(images) > len(keep):
                            skipped.append(f'runs/{run_id}/{section}/{report.name}: {len(images) - len(keep)} 张较早的截图')
                        for path in sorted(p for p in files if p not in images) + sorted(keep, key=lambda p: p.name):
                            add(path, f'runs/{run_id}/{section}/{path.relative_to(failures).as_posix()}')

        recent = []
        for item in history:
            row = {key: item.get(key) for key in ('task_name', 'outcome', 'error', 'started_at', 'finished_at', 'run_id')}
            if row['outcome'] == 'skipped' and not row['error'] and item.get('reason'):
                row['reason'] = item['reason']
            recent.append(row)
        report = [
            'YYS-MaaPlus 问题反馈',
            f'时间: {moment.isoformat(timespec="seconds")}',
            '',
            '用户描述:',
            (description or '').strip() or '（未填写）',
            '',
            '环境:',
            *_versions(Path(__file__).resolve().parents[2]),
            f'设备: {device.name} / {device.serial} / 配置 {device.config_file}',
            '',
            '最近的运行:',
            json.dumps(recent, ensure_ascii=False, indent=1),
        ]
        if skipped:
            report += ['', '因体积限制没有放进来的文件:', *skipped]
        bundle.writestr('说明.txt', '\n'.join(report) + '\n')

    filename = target.name
    last_failed = next((item for item in history if item.get('outcome') == 'failed'), None)
    subject = f"[YYS-MaaPlus 反馈] {last_failed.get('task_name') if last_failed else device.name} {moment:%Y-%m-%d %H:%M}"
    body = '\n'.join([
        (description or '').strip() or '（请在这里描述：做了什么、期望什么、实际发生了什么）',
        '',
        f'请把刚才下载的 {filename} 作为附件添加到这封邮件后再发送。',
    ])
    return {
        'filename': filename,
        'path': str(target),
        'size': target.stat().st_size,
        'email': FEEDBACK_EMAIL,
        'subject': subject,
        'body': body,
        'runs': wanted,
        'skipped': skipped,
        'download_url': f'/api/feedback/{filename}',
    }
