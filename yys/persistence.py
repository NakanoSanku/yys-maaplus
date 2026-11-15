"""Atomic journals. Corrupt state fails closed, never silently resets spending."""
import json
import math
from pathlib import Path
from contextlib import contextmanager
from contextvars import ContextVar


STATE_ROOT = Path(__file__).resolve().parents[1] / '.maaplus/state'
_STATE_ROOT_OVERRIDE = ContextVar('yys_state_root', default=None)


@contextmanager
def journal_scope(root):
    """Give console instances independent journals without changing CLI defaults."""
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
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
        temporary.replace(self.path)


class FosterDeadline(Journal):
    def __init__(self, root=None):
        super().__init__('foster', root)

    def due(self):
        value = self.read().get('next_due', 0)
        if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
            raise ValueError('Invalid persisted foster due time')
        return value

    def save(self, due, reason, **details):
        if not math.isfinite(due) or due < 0:
            raise ValueError('Invalid foster due time')
        self.write({'next_due': due, 'reason': reason, **details})
