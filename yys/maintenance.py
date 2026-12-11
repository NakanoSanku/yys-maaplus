"""Automatic cleanup of generated debug output under `.maaplus/`.

Live tests filled `.maaplus/runs` with 12 GB (10 GB of it the per-run `images/` debug buffer) and the
MaaFramework `native*/debug` folders with 5 GB of rotated `maafw.bak.*.log`. Nothing pruned them.

Policy, cheapest-to-lose first:
1. `runs/<id>/images/` (recent-recognition buffer) of runs older than `images_days` is deleted.
   `failures/` (failure reports with their own image copies), `run.jsonl` and `index.*` stay.
2. Whole run directories older than `run_days` are deleted.
3. If `runs/` is still larger than `runs_max_bytes`, the oldest runs lose `images/` first, then
   whole oldest runs go, until under the cap.
4. In each `native*/debug/`, rotated `maafw.bak.*.log` beyond the newest `native_keep` or older than
   `native_days` are deleted. The live `maafw.log` is never touched.
Runs written to within `protect_hours` are never touched (a task may be running). Only these known
generated paths are considered; `captures/`, `configs/`, `console/`, `state/` and loose files are left
alone. Every path is resolved and checked to stay inside `.maaplus/` before deletion.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import time
from typing import Any, Callable

_BAK_LOG = re.compile(r'^maafw\.bak\..+\.log$')
_RUN_ID = re.compile(r'^[0-9a-f]{32}$')
_ROLLBACK_DIR = re.compile(r'backup-before-import-\d{8}T\d{6}\.\d{6}')
_LEASE = re.compile(r'(?:discovery|[A-Za-z0-9._-]{1,24}-[0-9a-f]{16})\.lock')
GB = 1024 ** 3


@dataclass
class CleanupPolicy:
    images_days: float = 3.0
    run_days: float = 30.0
    runs_max_bytes: int = 3 * GB
    native_keep: int = 10
    native_days: float = 14.0
    protect_hours: float = 6.0

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> 'CleanupPolicy':
        base = cls()
        if not isinstance(raw, dict):
            return base
        out = {}
        for key, default in asdict(base).items():
            value = raw.get(key, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f'清理设置 {key} 必须是数字')
            if value < 0:
                raise ValueError(f'清理设置 {key} 不能是负数')
            out[key] = type(default)(value)
        if out['protect_hours'] < 1:
            raise ValueError('protect_hours 至少 1 小时，避免删掉正在运行的任务')
        return cls(**out)


@dataclass
class CleanupResult:
    dry_run: bool
    freed_bytes: int = 0
    images_removed: int = 0
    runs_removed: int = 0
    logs_removed: int = 0
    artifacts_removed: int = 0
    runs_bytes_after: int = 0
    finished_at: str = ''
    errors: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data['actions'] = data['actions'][:200]
        data['errors'] = data['errors'][:50]
        return data


def _scan_tree(path: Path) -> tuple[int, float]:
    total = 0
    try:
        latest = path.stat().st_mtime
    except OSError:
        latest = 0.0
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            st = entry.stat(follow_symlinks=False)
                            total += st.st_size
                            if st.st_mtime > latest:
                                latest = st.st_mtime
                    except OSError:
                        pass
        except OSError:
            pass
    return total, latest


def _tree_size(path: Path) -> int:
    return _scan_tree(path)[0]


def _scan_run(entry: Path) -> tuple[float, int, int]:
    total = 0
    images_bytes = 0
    try:
        latest = entry.stat().st_mtime
    except OSError:
        latest = 0.0
    try:
        with os.scandir(entry) as it:
            for child in it:
                try:
                    if child.is_dir(follow_symlinks=False):
                        sub_bytes, sub_mtime = _scan_tree(Path(child.path))
                        total += sub_bytes
                        if child.name == 'images':
                            images_bytes = sub_bytes
                        if sub_mtime > latest:
                            latest = sub_mtime
                    elif child.is_file(follow_symlinks=False):
                        st = child.stat(follow_symlinks=False)
                        total += st.st_size
                        if st.st_mtime > latest:
                            latest = st.st_mtime
                except OSError:
                    pass
    except OSError:
        pass
    return latest, images_bytes, total


def _inside(path: Path, root: Path) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        return False
    is_junction = getattr(path, 'is_junction', lambda: False)
    return resolved != root and resolved.is_relative_to(root) and not path.is_symlink() and not is_junction()


def _display_size(size: int) -> str:
    if size >= GB:
        return f'{size / GB:.1f} GB'
    if size >= 1024 ** 2:
        return f'{size / 1024 ** 2:.0f} MB'
    if size >= 1024:
        return f'{size / 1024:.0f} KB'
    return f'{size} B'


@dataclass
class _Run:
    path: Path
    mtime: float
    images_bytes: int
    total_bytes: int


def run_cleanup(maaplus_dir: Path, policy: CleanupPolicy | None = None, *, dry_run: bool = False,
                now: float | None = None, remove_tree: Callable[[Path], None] = shutil.rmtree,
                remove_file: Callable[[Path], None] = os.remove, lease_dir: Path | None = None) -> CleanupResult:
    policy = policy or CleanupPolicy()
    now = time.time() if now is None else now
    root = maaplus_dir.resolve()
    result = CleanupResult(dry_run=dry_run)
    protect_after = now - policy.protect_hours * 3600

    def drop_tree(path: Path, size: int, label: str) -> bool:
        if not _inside(path, root):
            result.errors.append(f'跳过不在 .maaplus 内的路径：{path}')
            return False
        result.actions.append(f'{label} {path.relative_to(root)} ({_display_size(size)})')
        if not dry_run:
            try:
                remove_tree(path)
            except OSError as exc:
                result.errors.append(f'{path.name}: {exc}')
                return False
        result.freed_bytes += size
        return True

    runs_root = root / 'runs'
    runs: list[_Run] = []
    protected_bytes = 0
    if runs_root.is_dir():
        for entry in runs_root.iterdir():
            if entry.is_dir() and _RUN_ID.fullmatch(entry.name) and _inside(entry, root):
                mtime, images_bytes, total_bytes = _scan_run(entry)
                if mtime >= protect_after:
                    protected_bytes += total_bytes
                else:
                    runs.append(_Run(entry, mtime, images_bytes, total_bytes))
            else:
                try:
                    if not entry.is_symlink() and entry.is_dir():
                        protected_bytes += _tree_size(entry)
                    elif not entry.is_symlink() and entry.is_file():
                        protected_bytes += entry.stat().st_size
                except OSError:
                    pass
    runs.sort(key=lambda r: r.mtime)

    alive: list[_Run] = []
    alive_bytes = 0
    for run in runs:
        age_days = (now - run.mtime) / 86400
        if age_days >= policy.run_days:
            if drop_tree(run.path, run.total_bytes, '删除旧运行'):
                result.runs_removed += 1
                continue
        elif age_days >= policy.images_days and run.images_bytes:
            if drop_tree(run.path / 'images', run.images_bytes, '删除调试截图'):
                result.images_removed += 1
                run.total_bytes -= run.images_bytes
                run.images_bytes = 0
        alive.append(run)
        alive_bytes += run.total_bytes

    total_runs_bytes = protected_bytes + alive_bytes
    for run in alive:  # oldest first
        if total_runs_bytes <= policy.runs_max_bytes:
            break
        if run.images_bytes and drop_tree(run.path / 'images', run.images_bytes, '超出容量，删除调试截图'):
            result.images_removed += 1
            run.total_bytes -= run.images_bytes
            total_runs_bytes -= run.images_bytes
            run.images_bytes = 0
    for run in alive:
        if total_runs_bytes <= policy.runs_max_bytes:
            break
        if drop_tree(run.path, run.total_bytes, '超出容量，删除旧运行'):
            result.runs_removed += 1
            total_runs_bytes -= run.total_bytes
    result.runs_bytes_after = max(0, total_runs_bytes)

    for native in sorted(root.glob('native*')):
        debug = native / 'debug'
        if not debug.is_dir() or not _inside(debug, root):
            continue
        logs = []
        for item in debug.iterdir():
            if item.is_file() and _BAK_LOG.fullmatch(item.name):
                try:
                    stat = item.stat()
                except OSError:
                    continue
                logs.append((stat.st_mtime, stat.st_size, item))
        logs.sort(reverse=True)  # newest first
        for index, (mtime, size, item) in enumerate(logs):
            too_many = index >= policy.native_keep
            too_old = (now - mtime) / 86400 >= policy.native_days
            if not (too_many or too_old) or mtime >= protect_after or not _inside(item, root):
                continue
            result.actions.append(f'删除旧框架日志 {item.relative_to(root)} ({_display_size(size)})')
            if not dry_run:
                try:
                    remove_file(item)
                except OSError as exc:
                    result.errors.append(f'{item.name}: {exc}')
                    continue
            result.freed_bytes += size
            result.logs_removed += 1

    def expired(path, days, *, base=root):
        if path.is_symlink() or not _inside(path, base):
            return
        try:
            if path.is_dir():
                size, stamp = _scan_tree(path)
            else:
                stat = path.stat()
                size, stamp = stat.st_size, stat.st_mtime
            if stamp >= min(protect_after, now - days * 86400):
                return
            if path.is_dir():
                if not drop_tree(path, size, '清理过期诊断资料'):
                    return
            else:
                result.actions.append(f'删除过期资料 {path.relative_to(base)} ({_display_size(size)})')
                if not dry_run:
                    remove_file(path)
                result.freed_bytes += size
            result.artifacts_removed += 1
        except (FileNotFoundError, PermissionError):
            return

    def expired_lease(path, base):
        if not _LEASE.fullmatch(path.name) or path.is_symlink() or not _inside(path, base):
            return
        with _lease_lock(path) as idle:
            if idle and os.name != 'nt':
                expired(path, policy.run_days, base=base)
        if idle and os.name == 'nt':
            # Windows won't unlink an open lock. If another lease races in, its handle prevents deletion.
            expired(path, policy.run_days, base=base)

    for category, age in (('captures', policy.images_days), ('feedback', policy.run_days),
                          ('skips', 3)):
        directory = root / category
        if directory.is_dir() and not directory.is_symlink() and _inside(directory, root):
            for path in directory.iterdir():
                expired(path, age)
    for path in root.glob('runs/*/skips/*'):
        expired(path, 3)
    console = root / 'console'
    for path in console.glob('history.db*.corrupt-*'):
        if path.is_file():
            expired(path, policy.run_days)
    from .console.audit_log import AUDIT_DAY
    audit_directory = console / 'audit'
    if audit_directory.is_dir() and not audit_directory.is_symlink() and _inside(audit_directory, root):
        for path in audit_directory.glob('*.jsonl'):
            if path.is_file() and AUDIT_DAY.fullmatch(path.name):
                expired(path, 90)
    for path in console.glob('backup-before-import-*'):
        if _ROLLBACK_DIR.fullmatch(path.name):
            expired(path, policy.run_days)
    for path in (root / 'plugin-notifications').glob('*.jsonl*'):
        if path.is_file() and re.fullmatch(r'[a-z][a-z0-9_-]{0,47}\.jsonl(?:\.previous)?', path.name):
            expired(path, policy.run_days)
    for path in root.glob('native*/debug/*'):
        if path.is_dir() or path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.json'):
            expired(path, policy.native_days)

    for directory in (root / 'leases', lease_dir):
        if directory is not None and directory.is_dir() and not directory.is_symlink():
            base = directory.resolve()
            for path in base.glob('*.lock'):
                expired_lease(path, base)

    if (console / 'history.db').is_file():
        from .console.history_index import trim_queue_history

        try:
            before = _history_bytes(console)
            removed = trim_queue_history(root.parent, min(protect_after, now - policy.run_days * 86400), dry_run=dry_run)
            if removed:
                result.actions.append(f'清理 {removed} 条过期执行历史')
            if not dry_run:
                result.freed_bytes += max(0, before - _history_bytes(console))
        except (sqlite3.Error, OSError) as error:
            result.errors.append(f'执行历史暂时无法清理（{type(error).__name__}）')

    result.finished_at = time.strftime('%Y-%m-%dT%H:%M:%S%z', time.localtime(now))
    return result


@contextmanager
def _lease_lock(path):
    try:
        lease = path.open('r+b')
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lease.close()
            raise
    except OSError:
        yield False
    else:
        with lease:
            yield True


def _history_bytes(console):
    total = 0
    for name in ('history.db', 'history.db-wal'):
        try:
            total += (console / name).stat().st_size
        except FileNotFoundError:
            continue
    return total


def storage_usage(maaplus_dir: Path) -> dict[str, int]:
    root = maaplus_dir.resolve()
    usage = {'runs': 0, 'native': 0, 'captures': 0}
    if (root / 'runs').is_dir():
        usage['runs'] = _tree_size(root / 'runs')
    for native in root.glob('native*'):
        if (native / 'debug').is_dir():
            usage['native'] += _tree_size(native / 'debug')
    for name in ('captures', 'feedback', 'leases', 'skips'):
        if (root / name).is_dir():
            usage[name] = _tree_size(root / name)
    return usage


def load_policy(path: Path) -> CleanupPolicy:
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return CleanupPolicy()
    except (OSError, json.JSONDecodeError):
        return CleanupPolicy()
    try:
        return CleanupPolicy.from_dict(raw.get('policy') if isinstance(raw, dict) else None)
    except ValueError:
        return CleanupPolicy()
