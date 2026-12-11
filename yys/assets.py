"""Resolve the same assets from a checkout or an installed wheel."""
import os
from pathlib import Path


SOURCE_ROOT = Path(__file__).resolve().parents[1]
PACKAGED = Path(__file__).resolve().parent / '_assets'


def _locate(env, packaged, source):
    if value := os.environ.get(env):
        return Path(value).expanduser().resolve()
    bundled = PACKAGED / packaged
    return bundled if bundled.exists() else SOURCE_ROOT / source


def resource_directory():
    return _locate('YYS_RESOURCE_DIR', 'resource', 'resource')


def web_directory():
    return _locate('YYS_WEB_DIST', 'web', 'console/web/dist')


def example_config():
    return _locate('YYS_CONFIG_EXAMPLE', 'config.example.toml', 'config.example.toml')
