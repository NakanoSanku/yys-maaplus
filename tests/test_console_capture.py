"""Idle-device screenshot for the console preview (no task controller)."""
from pathlib import Path
from types import SimpleNamespace
import subprocess
import pytest
from yys.console.discovery import PNG_SIGNATURE, adb_idle_capture, adb_idle_input
from yys.console.models import DeviceConfig


def device(**fields):
    base = dict(id='dev-1', name='MuMu', serial='127.0.0.1:16384', adb_path='adb',
                config_file='config.live.toml', enabled=True)
    base.update(fields)
    return DeviceConfig(**base)


def test_idle_capture_runs_one_screencap_and_returns_png(tmp_path):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout=PNG_SIGNATURE + b'data', stderr=b'')

    png = adb_idle_capture(device(), tmp_path, runner=runner)
    assert png.startswith(PNG_SIGNATURE)
    assert calls == [['adb', '-s', '127.0.0.1:16384', 'exec-out', 'screencap', '-p']]


@pytest.mark.parametrize('result,message', [
    (SimpleNamespace(returncode=1, stdout=b'', stderr=b'error: device offline'), 'device offline'),
    (SimpleNamespace(returncode=0, stdout=b'not a png', stderr=b''), '不是 PNG'),
])
def test_idle_capture_rejects_failures(tmp_path, result, message):
    with pytest.raises(RuntimeError, match=message):
        adb_idle_capture(device(), tmp_path, runner=lambda command, **kwargs: result)


def test_idle_capture_timeout_and_missing_serial(tmp_path):
    def slow(command, **kwargs):
        raise subprocess.TimeoutExpired(command, 15)

    with pytest.raises(RuntimeError, match='超时'):
        adb_idle_capture(device(), tmp_path, runner=slow)
    with pytest.raises(RuntimeError, match='ADB 地址'):
        adb_idle_capture(device(serial=''), tmp_path, runner=slow)


def test_idle_capture_refuses_non_adb_program(tmp_path):
    with pytest.raises(ValueError):
        adb_idle_capture(device(adb_path='cmd.exe'), tmp_path, runner=lambda *a, **k: None)


def test_production_app_wires_idle_device_io(tmp_path, monkeypatch):
    # Before 2026-11-14 the server built ConsoleService without it: idle devices had no preview.
    from yys.console import api as api_module
    seen = {}

    class Recorder:
        def __init__(self, **kwargs):
            seen.update(kwargs)
            self.workspace_dir = kwargs['workspace_dir']

    monkeypatch.setattr(api_module, 'ConsoleService', Recorder)
    api_module.create_app(workspace_dir=tmp_path)
    assert seen['idle_capture_fn'] is adb_idle_capture
    assert seen['idle_input_fn'] is adb_idle_input
