from contextlib import contextmanager, nullcontext
from io import BytesIO
import sys
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from yys import replay_bundle, tray, window_manager
from yys.bootstrap import DeviceLeaseBusy
from yys.console import studio_devices, studio_tools
from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.console.squad import SquadCoordinator, SquadMember, scope
from yys.emulator_power import EmulatorPower, PowerSettings


@pytest.mark.parametrize('vendor_path', [None, 'test-adb.exe'])
def test_instance_display_uses_resolved_adb_path(monkeypatch, vendor_path):
    service = SimpleNamespace(_lifecycle_lock=nullcontext(), _discovery_runner=object())
    instance = SimpleNamespace(running=True, address='127.0.0.1:16000')
    adapter = SimpleNamespace(adb_path=Mock(return_value=vendor_path))
    identity = Mock(return_value='offline-id')
    repair = Mock()
    monkeypatch.setattr(studio_devices, 'instance_for', lambda *_: (adapter, instance))
    monkeypatch.setattr(studio_devices, 'device_lease', lambda _identity: nullcontext())
    monkeypatch.setattr(studio_devices.adb, 'check_and_repair_display', repair)
    monkeypatch.setattr('yys.bootstrap.resolve_device_identity', identity)

    assert studio_devices.repair_instance_display(service, 'mumu', 1) == {'ok': True}
    identity.assert_called_once_with(instance.address, vendor_path or 'adb', runner=service._discovery_runner)
    repair.assert_called_once_with(vendor_path or 'adb', instance.address, repair=True, runner=service._discovery_runner)


def test_device_diagnostics_does_not_probe_a_leased_device(tmp_path, monkeypatch):
    device = SimpleNamespace(serial='offline', identity='locked', adb_path='adb')
    service = SimpleNamespace(workspace_dir=tmp_path, _ensure_device=lambda _: device, _discovery_runner=None)

    @contextmanager
    def busy(_identity):
        raise DeviceLeaseBusy('test lease')
        yield

    monkeypatch.setattr(studio_devices, 'device_lease', busy)
    monkeypatch.setattr(studio_devices.emulators, 'match_address', lambda *args, **kwargs: None)
    monkeypatch.setattr(studio_devices.adb, 'adb', lambda *_a, **_kw: pytest.fail('leased device was probed'))
    result = studio_devices.diagnose(service, 'test')
    assert result['ipc_latency_ms'] is None and '设备正在运行' in result['display']['detail']


def test_studio_requires_device_for_account_and_reuses_dry_run_resources(monkeypatch):
    with pytest.raises(ValueError, match='必须指定模拟器'):
        studio_tools.config_change(None, {'account_id': 'alt'}, migrate=True)

    loaders = []

    @contextmanager
    def runtime(**options):
        loaders.append(options['resource_loader'])
        yield object()

    monkeypatch.setattr('yys.diagnostics.image_runtime', runtime)
    monkeypatch.setattr('maaplus.Tick', lambda *_: None)
    monkeypatch.setattr(studio_tools, 'observed_image', lambda *_: Image.new('RGB', (16, 9)))
    monkeypatch.setattr('yys.ui.screens.activities.monthly_challenge_1.declarative_markers', lambda _: {})
    events = SimpleNamespace(load=lambda _: object())
    assert studio_tools.test_event(None, events, 'one', 'fake') == {'items': []}
    assert studio_tools.test_event(None, events, 'one', 'fake') == {'items': []}
    assert loaders[0] is loaders[1]


def test_replay_index_reads_only_the_selected_picture(tmp_path, monkeypatch):
    folder = tmp_path / 'report'
    images = folder / 'images'
    images.mkdir(parents=True)
    with BytesIO() as output:
        Image.new('RGB', (32, 24)).save(output, 'PNG')
        png = output.getvalue()
    (folder / 'summary.json').write_text('{}')
    for name in ('b.png', 'a.png', 'c.png'):
        (images / name).write_bytes(png)
    reader = Mock(wraps=replay_bundle._read_directory_member)
    monkeypatch.setattr(replay_bundle, '_read_directory_member', reader)
    assert replay_bundle.read_directory_frame(tmp_path, 1).name == 'b.png'
    assert reader.call_count == 1
    assert reader.call_args.args[-1] == 'report/images/b.png'
    with pytest.raises(IndexError):
        replay_bundle.read_directory_frame(tmp_path, 3)
    assert reader.call_count == 1


def test_expired_squad_releases_devices_without_an_observer():
    now = 0
    registry = SquadCoordinator(clock=lambda: now, ready_timeout=10, heartbeat_timeout=20)
    members = [SquadMember(str(index), 'account', f'角色{index}') for index in range(2)]
    initial = registry.create(members)
    now = 10
    ready = registry.create(members)
    assert registry.state(initial)[0] == 'aborted'
    for member in members:
        registry.state(ready, member.device_id, arrive=True)
    now = 29
    with scope(registry, ready, '0'):
        pass
    with pytest.raises(ValueError, match='已加入'):
        registry.create(members)
    now = 30
    active = registry.create(members)
    assert registry.state(ready)[0] == 'aborted'
    registry.retire_device('0')
    assert registry.state(active)[0] == 'aborted'


def test_tray_reports_manual_hold_and_keeps_menu_off_message_thread(caplog):
    states = [{'id': 'demo', 'name': '离线设备', 'worker': {'state': 'idle'}, 'manual_hold': {'run_id': 'hold'}}]
    assert list(tray._worker_attention(states).values()) == ['离线设备']
    running, release, next_action = Event(), Event(), Event()

    def blocked():
        running.set()
        assert release.wait(3)
        raise RuntimeError('offline')

    actions = tray._MenuActions()
    try:
        actions.submit('开始', blocked)
        assert running.wait(3)
        actions.submit('停止', next_action.set)
        assert not next_action.is_set()
        release.set()
        assert next_action.wait(3)
        assert '托盘操作失败' in caplog.text
    finally:
        release.set()
        actions.close()


def test_tray_lan_command_is_explicit(monkeypatch):
    from yys.cli import main

    run = Mock(return_value=0)
    monkeypatch.setattr(tray, 'run', run)
    assert main(['tray', '--lan', '--port', '18891']) == 0
    assert run.call_args.kwargs['lan'] and run.call_args.kwargs['port'] == 18891


@pytest.mark.parametrize('partially_applied', [False, True])
def test_failed_standby_rolls_back_unchanged_or_preserves_recovery(tmp_path, partially_applied):
    fps = 60

    def rate(_index, value=None):
        nonlocal fps
        if value == 15:
            if partially_applied:
                fps = 15
            raise RuntimeError('command failed')
        if value is not None:
            fps = value
        return fps

    instance = SimpleNamespace(vendor='mumu', index=1)
    power = EmulatorPower(tmp_path, resolver=lambda *_a, **_kw: (SimpleNamespace(frame_rate=rate), instance))
    device = SimpleNamespace(id='d', identity='one', serial='127.0.0.1:19800')
    try:
        with pytest.raises(RuntimeError, match='command failed'):
            power._sleep(device, PowerSettings(enabled=True))
        if partially_applied:
            assert power.standby.read()['d']['pending']
            power.before_start(device)
        assert not power.standby.read()
        assert fps == 60
    finally:
        power.close()


def test_standby_api_clears_only_stale_records_after_confirmation(tmp_path, monkeypatch):
    monkeypatch.setattr('yys.console.service.resolve_device_identity', lambda *_a, **_kw: 'current')
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.add_device({'id': 'local', 'serial': 'current-serial', 'name': '离线'})
    service.pool.power.standby.write({
        'local': {'identity': 'old', 'serial': 'old-serial', 'vendor': 'mumu', 'index': 2, 'fps': 60},
    })
    with TestClient(create_app(service, owns_service=True)) as client:
        path = '/api/emulators/power/standby'
        assert client.get(path).json()['items'][0]['recorded_serial'] == 'old-serial'
        assert client.delete(path + '/local').status_code == 400
        assert client.delete(path + '/local?confirm=true').json() == {'removed': True}
        assert client.get(path).json() == {'items': []}
        service.pool.power.standby.write({'local': {'identity': 'current', 'serial': 'current-serial'}})
        assert client.delete(path + '/local?confirm=true').status_code == 400


def test_window_selection_filters_hidden_ime_and_tool_windows():
    api = window_manager._Windows.__new__(window_manager._Windows)
    api._process = lambda hwnd: 42
    api.window_callback = lambda func: func
    api.api = SimpleNamespace(
        IsWindowVisible=lambda hwnd: hwnd != 2,
        GetWindowLongW=lambda hwnd, _: 0x80 if hwnd == 3 else 0,
        GetClassNameW=lambda hwnd, buff, _: setattr(buff, 'value', 'MSCTFIME UI' if hwnd == 4 else 'Display') or 1,
        EnumWindows=lambda callback, _: [callback(hwnd, 0) for hwnd in (2, 3, 4, 9)],
        GetWindowRect=lambda _hwnd, rect: setattr(rect._obj, 'right', 1200) or setattr(rect._obj, 'bottom', 720) or True,
    )
    assert api.window(SimpleNamespace(pid=42, hwnd=0)) == 9
    assert api.window(SimpleNamespace(pid=42, hwnd=2)) == 2  # reported main HWND can be restored after hiding


def test_existing_com_apartment_is_used_without_uninitializing_it(monkeypatch):
    error = OSError('existing MTA')
    error.winerror = -2147417850
    close = Mock()
    mute = Mock()
    monkeypatch.setitem(sys.modules, 'comtypes', SimpleNamespace(CoInitialize=Mock(side_effect=error), CoUninitialize=close))
    sessions = [SimpleNamespace(ProcessId=6, SimpleAudioVolume=SimpleNamespace(SetMute=mute))]
    monkeypatch.setitem(sys.modules, 'pycaw.pycaw', SimpleNamespace(AudioUtilities=SimpleNamespace(GetAllSessions=lambda: sessions)))
    assert window_manager.mute_processes({6}, True) == 1
    mute.assert_called_once_with(1, None)
    close.assert_not_called()
