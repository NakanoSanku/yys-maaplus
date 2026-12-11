"""Durable same-directory file replacement shared by CLI and console stores."""
from __future__ import annotations

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=f'.{path.name}.', suffix='.tmp', delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        for delay in (0.01, 0.05, 0.10, 0.2, 0.4, 0.74, None):
            try:
                os.replace(temporary, path)
                return
            except PermissionError as error:
                if delay is None or getattr(error, 'winerror', None) not in (5, 32, 33):
                    raise
                sleep(delay)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode('utf-8'))


def atomic_copy_file(source: Path, target: Path) -> None:
    atomic_write_bytes(target, source.read_bytes())
