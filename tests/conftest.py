"""All tests are device-free; accidental live bootstrap must fail immediately."""
import sys
import os
import pytest

sys.dont_write_bytecode = True  # editable MaaPlus is read-only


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


@pytest.fixture
def fake_clock(monkeypatch):
    import time
    import maaplus.scripts
    import yys.steps.common
    clock = [time.monotonic()]
    monkeypatch.setattr(maaplus.scripts, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(yys.steps.common, 'monotonic', lambda: clock[0])
    return clock
