"""Small project state, separate from user settings. Caller owns the live lease."""
import json
import math
from pathlib import Path


class RefreshCooldown:
    def __init__(self, path=None):
        from .persistence import Journal
        self.path = Path(path) if path else Journal('personal').path

    def read(self):
        if not self.path.exists():
            return 0.0
        data = json.loads(self.path.read_text(encoding='utf-8'))
        deadline = data['refresh_until']
        if type(deadline) not in (int, float) or not math.isfinite(deadline) or deadline < 0:
            raise ValueError('Invalid persisted personal refresh deadline; refusing refresh')
        return deadline

    def start(self, now):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'refresh_until': now + 300}), encoding='utf-8')
        temporary.replace(self.path)
        return now + 300
