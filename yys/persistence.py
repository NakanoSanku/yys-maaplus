"""Atomic journals. Corrupt state fails closed, never silently resets spending."""

import hashlib
import json
import math
import os
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from time import sleep

from .paths import within_project


def _atomic_write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'.{path.name}.{uuid.uuid4().hex[:8]}.tmp')
    try:
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
                             encoding='utf-8', newline='\n')
        for delay in (0.01, 0.05, 0.10):
            try:
                os.replace(temporary, path)
                return
            except PermissionError as error:
                if getattr(error, 'winerror', None) not in (5, 32):
                    raise
                sleep(delay)
        os.replace(temporary, path)
    except OSError:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# ── 任务记录 ────────────────────────────────────────────────────

STATE_ROOT = Path(__file__).resolve().parents[1] / '.maaplus/state'
_STATE_ROOT_OVERRIDE = ContextVar('yys_state_root', default=None)
LEGACY_JOURNALS = ('daily', 'purchases', 'foster', 'personal', 'barrier_card')
ROSTER_CATALOG_JOURNAL = 'roster_catalog'


@contextmanager
def journal_scope(root):
    """Bind task journals to the current device for this run."""
    token = _STATE_ROOT_OVERRIDE.set(Path(root))
    try:
        yield
    finally:
        _STATE_ROOT_OVERRIDE.reset(token)


class Journal:
    def __init__(self, name, root=None):
        root = root if root is not None else (_STATE_ROOT_OVERRIDE.get() or STATE_ROOT)
        self.path = Path(root) / (name + '.json')

    def read(self):
        if not self.path.exists():
            return {}
        value = json.loads(self.path.read_text(encoding='utf-8'))
        if not isinstance(value, dict):
            raise ValueError(f'Invalid journal: {self.path}')
        return value

    def write(self, value):
        _atomic_write_json(self.path, value)


def device_state_root(workspace: Path, identity: str) -> Path:
    if not identity:
        raise ValueError('无法确定任务记录所属的设备')
    key = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:24]
    return within_project(workspace / '.maaplus/state/devices' / key, workspace)


def initialize_device_state(workspace: Path, identity: str) -> Path:
    root = device_state_root(workspace, identity)
    migration = _legacy_migration(workspace).read()
    if migration.get('device') == root.name and not migration.get('complete'):
        raise RuntimeError('设备状态迁移尚未完成，请重新运行 yys migrate-state')
    return root


def _legacy_migration(workspace: Path) -> Journal:
    root = within_project(workspace / '.maaplus/state', workspace)
    marker = Journal('legacy_owner', root=root)
    within_project(marker.path, workspace)
    return marker


def migrate_legacy_state(workspace: Path, identity: str) -> Path:
    """Copy explicitly attributed legacy records while the caller holds both leases."""
    root = device_state_root(workspace, identity)
    migration = _legacy_migration(workspace)
    owner = migration.read()
    if owner and owner.get('device') != root.name:
        raise ValueError('旧任务记录已认领给另一台设备')
    if owner.get('complete'):
        return root

    copies = []
    found = False
    for name in LEGACY_JOURNALS:
        source = Journal(name, root=migration.path.parent)
        target = Journal(name, root=root)
        within_project(source.path, workspace)
        within_project(target.path, workspace)
        if not source.path.is_file():
            continue
        found = True
        value = source.read()
        if target.path.exists():
            if target.read() != value:
                raise ValueError(f'{name}.json 的旧记录和设备记录不同，请核对归属后再迁移')
        else:
            copies.append((target, value))
    if not found and not owner:
        return root

    migration.write({'device': root.name, 'complete': False})
    for target, value in copies:
        target.write(value)
    migration.write({'device': root.name, 'complete': True})
    return root


class FosterDeadline(Journal):
    def __init__(self, root=None):
        super().__init__('foster', root)

    def due(self):
        value = self.read().get('next_due', 0)
        if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
            raise ValueError('Invalid persisted foster due time')
        return value

    def save(self, due, reason, **details):
        if type(due) not in (float, int) or not math.isfinite(due) or due < 0:
            raise ValueError('Invalid foster due time')
        self.write({'next_due': due, 'reason': reason, **details})


# ── 刷新冷却 ────────────────────────────────────────────────────
# Small project state, separate from user settings. Caller owns the live lease.

class RefreshCooldown:
    def __init__(self, path=None):
        self.path = Path(path) if path else Journal('personal').path

    def read(self):
        if not self.path.exists():
            return 0.0
        data = json.loads(self.path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or 'refresh_until' not in data:
            raise ValueError('Invalid persisted personal refresh deadline; refusing refresh')
        deadline = data['refresh_until']
        if type(deadline) not in (int, float) or not math.isfinite(deadline) or deadline < 0:
            raise ValueError('Invalid persisted personal refresh deadline; refusing refresh')
        return deadline

    def start(self, now):
        if type(now) not in (int, float) or not math.isfinite(now) or now < 0:
            raise ValueError('Invalid refresh start time')
        deadline = now + 300
        _atomic_write_json(self.path, {'refresh_until': deadline})
        return deadline
