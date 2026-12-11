"""All tests are device-free; accidental live bootstrap must fail immediately."""
import sys
import os
import pytest

sys.dont_write_bytecode = True


def pytest_collection_modifyitems(items):
    if os.environ.get('YYS_SKIP_NATIVE') == '1':
        skip = pytest.mark.skip(reason='native MaaFramework explicitly unavailable')
        for item in items:
            if item.get_closest_marker('native'):
                item.add_marker(skip)


@pytest.fixture(autouse=True)
def forbid_devices(monkeypatch):
    from maa.toolkit import Toolkit
    from maa.controller import AdbController

    def forbidden(*args, **kwargs):
        raise AssertionError('Tests may not discover/connect any device or ADB')
    monkeypatch.setattr(Toolkit, 'find_adb_devices', forbidden)
    monkeypatch.setattr(AdbController, '__init__', forbidden)
    # Test devices use in-memory images. Tests of display and vendor management inject their own transports.
    monkeypatch.setattr('yys.emulators.adapters', lambda: [])
    monkeypatch.setattr('yys.bootstrap.check_and_repair_display', lambda *args, **kwargs: None)


@pytest.fixture
def fake_clock(monkeypatch):
    import time
    import maaplus.scripts
    import yys.steps
    import yys.guards
    clock = [time.monotonic()]
    monkeypatch.setattr(maaplus.scripts, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(yys.steps, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(yys.guards, 'monotonic', lambda: clock[0])
    return clock
