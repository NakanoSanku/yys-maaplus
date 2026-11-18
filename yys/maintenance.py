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

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any, Callable

_BAK_LOG = re.compile(r'^maafw\.bak\..+\.log$')
_RUN_ID = re.compile(r'^[0-9a-f]{32}$')
GB = 1024 ** 3


@dataclass
class CleanupPolicy:
    images_days: float = 3
    run_days: float = 30
    runs_max_bytes: int = 3 * GB
    native_keep: int = 10
    native_days: float = 14
    protect_hours: float = 6

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> 'CleanupPolicy':
        base = cls()
        if not isinstance(raw, dict):
            return base
        out = {}
        for key, default in asdict(base).items():
            value = raw.get(key, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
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
    runs_bytes_after: int = 0
    finished_at: str = ''
    errors: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data['actions'] = data['actions'][:200]
        data['errors'] = data['errors'][:50]
        return data


def _tree_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


def _latest_mtime(path: Path) -> float:
    latest = 0.0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                latest = max(latest, (Path(root) / name).stat().st_mtime)
            except OSError:
                pass
    try:
        latest = max(latest, path.stat().st_mtime)
    except OSError:
        pass
    return latest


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
                remove_file: Callable[[Path], None] = os.remove) -> CleanupResult:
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
    if runs_root.is_dir():
        for entry in runs_root.iterdir():
            if not entry.is_dir() or not _RUN_ID.fullmatch(entry.name) or not _inside(entry, root):
                continue
            mtime = _latest_mtime(entry)
            if mtime >= protect_after:
                continue
            images = entry / 'images'
            runs.append(_Run(entry, mtime, _tree_size(images) if images.is_dir() else 0, _tree_size(entry)))
    runs.sort(key=lambda r: r.mtime)
    protected_bytes = (_tree_size(runs_root) if runs_root.is_dir() else 0) - sum(r.total_bytes for r in runs)

    alive: list[_Run] = []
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

    def runs_total() -> int:
        return protected_bytes + sum(r.total_bytes for r in alive)

    for run in alive:  # oldest first
        if runs_total() <= policy.runs_max_bytes:
            break
        if run.images_bytes and drop_tree(run.path / 'images', run.images_bytes, '超出容量，删除调试截图'):
            result.images_removed += 1
            run.total_bytes -= run.images_bytes
            run.images_bytes = 0
    for run in list(alive):
        if runs_total() <= policy.runs_max_bytes:
            break
        if drop_tree(run.path, run.total_bytes, '超出容量，删除旧运行'):
            result.runs_removed += 1
            alive.remove(run)
    result.runs_bytes_after = max(0, runs_total())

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

    result.finished_at = time.strftime('%Y-%m-%dT%H:%M:%S%z', time.localtime(now))
    return result


def storage_usage(maaplus_dir: Path) -> dict[str, int]:
    root = maaplus_dir.resolve()
    usage = {'runs': 0, 'native': 0, 'captures': 0}
    if (root / 'runs').is_dir():
        usage['runs'] = _tree_size(root / 'runs')
    for native in root.glob('native*'):
        if (native / 'debug').is_dir():
            usage['native'] += _tree_size(native / 'debug')
    if (root / 'captures').is_dir():
        usage['captures'] = _tree_size(root / 'captures')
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
