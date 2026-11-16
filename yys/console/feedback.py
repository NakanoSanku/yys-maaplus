"""One-click problem report: a single zip with what a developer needs to diagnose a run.

Nothing is sent anywhere by this module. The console builds the zip locally, the browser
downloads it and opens the user's own mail program addressed to the developer; the user
attaches the file and presses send, so they see exactly what leaves their machine.
"""
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import Any
import zipfile

from .history import _run_roots

FEEDBACK_EMAIL = os.environ.get('YYS_FEEDBACK_EMAIL', 'KateTseng.dev@gmail.com')
MAX_BYTES = 20 * 1024 * 1024          # most mail providers refuse attachments over 25 MB
MAX_TRACE_BYTES = 60 * 1024 * 1024    # run.jsonl is text and shrinks ~15x; skip only absurd ones
FILENAME = re.compile(r'^yys-feedback-\d{8}-\d{6}\.zip$')
CONSOLE_STATE = ('history.json', 'queues.json', 'schedules.json')
MAX_IMAGES_PER_FAILURE = 8            # frames are ~100 ms apart; the last few show where it stuck


def feedback_dir(workspace_dir: Path) -> Path:
    return Path(workspace_dir) / '.maaplus/feedback'


def resolve_feedback_file(workspace_dir: Path, filename: str) -> Path:
    if not FILENAME.match(filename or ''):
        raise KeyError('feedback file not found')
    path = feedback_dir(workspace_dir) / filename
    if not path.is_file():
        raise KeyError('feedback file not found')
    return path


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


def _run_dir(workspace_dir: Path, run_id: str) -> Path | None:
    if not re.fullmatch(r'[0-9a-fA-F]{8,64}', run_id or ''):
        return None
    for root in _run_roots(workspace_dir):
        candidate = (root / run_id).resolve()
        if candidate.is_dir() and candidate.is_relative_to(root):
            return candidate
    return None


def steps_from_trace(trace: Path) -> str:
    """The step log of a finished run, rebuilt from run.jsonl (the live log pane is memory only)."""
    from .narration import StepNarrator
    lines: list[str] = []
    now = [0.0]
    stamp = ['']
    narrator = StepNarrator(
        lambda **entry: lines.append(f"{stamp[0]} {entry['level']:<7} [{entry['task']}] {entry['message']}"),
        clock=lambda: now[0])
    with trace.open(encoding='utf-8', errors='replace') as handle:
        for raw in handle:
            if '"maa.' in raw[:160]:
                continue
            try:
                row = json.loads(raw)
                event = row.pop('event')
                stamp[0] = str(row.get('timestamp') or '')
                now[0] = datetime.fromisoformat(stamp[0]).timestamp()
            except (ValueError, KeyError, TypeError):
                continue
            narrator.feed(event, row)
    return '\n'.join(lines) + '\n'


def build_feedback(service, device_id: str, description: str = '', *, now: datetime | None = None) -> dict[str, Any]:
    device = service._ensure_device(device_id)
    workspace = Path(service.workspace_dir)
    moment = now or datetime.now().astimezone()
    filename = f'yys-feedback-{moment:%Y%m%d-%H%M%S}.zip'
    target_dir = feedback_dir(workspace)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / filename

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
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as bundle:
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
        for name in CONSOLE_STATE:
            path = workspace / '.maaplus/console' / name
            if path.is_file():
                add(path, f'console/{name}')
        for run_id in wanted:
            run_dir = _run_dir(workspace, run_id)
            if run_dir is None:
                continue
            trace = run_dir / 'run.jsonl'
            if trace.is_file():
                if trace.stat().st_size > MAX_TRACE_BYTES:
                    skipped.append(f'runs/{run_id}/run.jsonl ({trace.stat().st_size // 1024} KB)')
                else:
                    add(trace, f'runs/{run_id}/run.jsonl', cost=trace.stat().st_size // 10)
                    try:
                        bundle.writestr(f'runs/{run_id}/steps.txt', steps_from_trace(trace))
                    except OSError:
                        pass
            failures = run_dir / 'failures'
            if failures.is_dir():
                for report in sorted(p for p in failures.iterdir() if p.is_dir()):
                    files = [p for p in report.rglob('*') if p.is_file()]
                    images = sorted((p for p in files if p.suffix.lower() == '.png'), key=lambda p: p.name)
                    keep = set(images[-MAX_IMAGES_PER_FAILURE:])
                    if len(images) > len(keep):
                        skipped.append(f'runs/{run_id}/failures/{report.name}: {len(images) - len(keep)} 张较早的截图')
                    for path in sorted(p for p in files if p not in images) + sorted(keep, key=lambda p: p.name):
                        add(path, f'runs/{run_id}/failures/{path.relative_to(failures).as_posix()}')

        recent = [{key: item.get(key) for key in ('task_name', 'outcome', 'error', 'started_at', 'finished_at', 'run_id')}
                  for item in history]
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
