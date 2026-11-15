"""Per-emulator persistent journals; preserve the existing foster timer for migration."""
import hashlib
from pathlib import Path
from .paths import within_project


def device_state_root(workspace: Path, identity: str) -> Path:
    key = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:24]
    return within_project(workspace / '.maaplus/state/devices' / key, workspace)


def initialize_device_state(workspace: Path, identity: str) -> Path:
    from .models import read_json, write_json
    root = device_state_root(workspace, identity)
    marker = root / '.initialized'
    if not marker.exists():
        root.mkdir(parents=True, exist_ok=True)
        for name in ('daily', 'purchases', 'foster', 'personal'):
            source = within_project(workspace / '.maaplus/state' / f'{name}.json', workspace)
            target = root / f'{name}.json'
            if source.is_file() and not target.exists():
                write_json(target, read_json(source, {}))
        marker.write_text('1', encoding='utf-8')
    return root
