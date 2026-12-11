from dataclasses import replace
from types import SimpleNamespace

import pytest

from yys import adb, bootstrap, emulators
from yys.emulators import adapters as registered_adapters
from yys.console.paths import validate_adb_path
from yys.settings import Settings


def output(text):
    return SimpleNamespace(stdout=text, stderr='', returncode=0)


@pytest.mark.parametrize('usage', [
    'modify [--name|--index] [--resolution w,h,dpi]\nglobalsetting [--fps 60]',
    'modify [--name] [--fps 60]',
    'modify [--index 0] [--fps-mode auto]',
])
def test_ld_standby_skips_managers_without_an_indexed_fps_option(tmp_path, monkeypatch, usage):
    from yys.emulator_power import EmulatorPower, PowerSettings

    manager = tmp_path / 'ldconsole.exe'
    manager.touch()
    adapter = emulators.EmulatorAdapter('ld', tmp_path, manager)
    calls = []

    def fake(command, **_):
        calls.append(command[1:])
        return output(usage)

    monkeypatch.setattr(emulators, 'run_command', fake)
    row = emulators.Instance('ld', 2, 'LD', 'emulator-5558', True)
    power = EmulatorPower(tmp_path, resolver=lambda *_a, **_kw: (adapter, row))
    try:
        device = SimpleNamespace(id='d', serial=row.address, identity='fake')
        power._sleep(device, PowerSettings(enabled=True))
        power._sleep(device, PowerSettings(enabled=True))
        assert calls == [[]] and not power.standby.read()
    finally:
        power.close()


def test_ld_standby_reads_sets_and_restores_only_the_bound_instance(tmp_path, monkeypatch):
    import json
    from yys.emulator_power import EmulatorPower, PowerSettings

    directory = tmp_path / 'vms' / 'config'
    directory.mkdir(parents=True)
    manager = tmp_path / 'ldconsole.exe'
    manager.touch()
    bound, peer = (directory / f'leidian{i}.config' for i in (2, 3))
    bound.write_text('{"basicSettings.fps":90}', encoding='utf8')
    peer.write_text('{"basicSettings.fps":120}', encoding='utf8')
    adapter = emulators.EmulatorAdapter('ld', tmp_path, manager)
    calls = []

    def fake(command, **_):
        args = command[1:]
        if not args:
            return output('modify [--name|--index]\n   [--fps <10..120>]\nglobalsetting [--fps 60]')
        assert args[:4] == ['modify', '--index', '2', '--fps']
        calls.append(args[-1])
        bound.write_text(json.dumps({'basicSettings.fps': int(args[-1])}), encoding='utf8')
        return output('')

    monkeypatch.setattr(emulators, 'run_command', fake)
    row = emulators.Instance('ld', 2, 'LD', 'emulator-5558', True)
    resolver = lambda *_a, **_kw: (adapter, row)
    device = SimpleNamespace(id='d', serial=row.address, identity='fake', safe_mode=False)
    power = EmulatorPower(tmp_path, resolver=resolver)
    try:
        power._sleep(device, PowerSettings(enabled=True))
        assert power.standby.read()['d']['fps'] == 90 and adapter.frame_rate(2) == 15
    finally:
        power.close()
    power = EmulatorPower(tmp_path, resolver=resolver)
    try:
        power.before_start(device)
        assert adapter.frame_rate(2) == 90 and not power.standby.read()
        assert calls == ['15', '90'] and json.loads(peer.read_text())['basicSettings.fps'] == 120
        bound.write_text('{}', encoding='utf8')
        with pytest.raises(ValueError, match='当前帧率'):
            adapter.frame_rate(2, 15)
        assert len(calls) == 2
    finally:
        power.close()


def test_vendor_inventory_covers_stopped_instances_and_verified_vendor_adb(tmp_path, monkeypatch):
    root = tmp_path / 'installed'
    directory = root / 'nx_main'
    directory.mkdir(parents=True)
    manager, executable = directory / 'MuMuManager.exe', directory / 'adb.exe'
    manager.touch()
    executable.touch()
    monkeypatch.setattr(emulators, 'adapters', registered_adapters)
    monkeypatch.setattr(emulators, 'registry_roots', lambda: [('mumu', root)])
    commands = []
    def run(command, **opts):
        commands.append(command)
        if 'info' in command:
            return output('{"0":{"name":"主号","is_android_started":true,"adb_host_ip":"127.0.0.1","adb_port":16384},'
                          '"1":{"name":"小号","is_android_started":false}}')
        return output('{"errcode":0}')
    monkeypatch.setattr(emulators, 'run_command', run)
    adapter, running = emulators.match_address('127.0.0.1:16384')
    rows = adapter.instances()
    assert running.index == 0 and len(rows) == 2 and not rows[1].running
    assert adapter.extras(running)['extras']['mumu']['path'] == str(root)
    assert validate_adb_path(str(executable), tmp_path / 'project') == str(executable)
    adapter.launch(1, headless=True)
    adapter.restart(1)
    adapter.shutdown(1)
    assert [cmd[-1] for cmd in commands[-4:]] == ['launch', 'hide_window', 'restart', 'shutdown']


def test_explicit_serial_uses_extras_then_falls_back_when_ipc_cannot_capture(tmp_path, monkeypatch):
    row = emulators.Instance('ld', 0, 'LD9', 'emulator-5554', True, pid=123)
    adapter = emulators.EmulatorAdapter('ld', tmp_path, tmp_path / 'ldconsole.exe')
    monkeypatch.setattr(emulators, 'inventory', lambda: [(adapter, row)])
    calls = []
    def controller(**options):
        calls.append(options)
        def job(ok):
            return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=ok))
        return SimpleNamespace(post_connection=lambda: job(True), post_screencap=lambda: job(False),
                               set_screenshot_target_long_side=lambda _: True)
    monkeypatch.setattr(bootstrap, 'AdbController', controller)
    _, address, _ = bootstrap.connect_device(Settings(), serial='emulator-5554')
    assert address == row.address and calls[0]['config']['extras']['ld']['pid'] == 123
    assert 'config' not in calls[1] and calls[1]['screencap_methods'] & bootstrap.MaaAdbScreencapMethodEnum.RawByNetcat


def test_display_repair_requires_opt_in_and_verifies_after_writes():
    writes = []
    values = {'size': '720x1280', 'density': '320', 'rotation': '0'}
    def run(command, **opts):
        args = command[3:]
        assert opts['timeout'] > 0 and 'creationflags' in opts
        if args[:2] == ['shell', 'wm']:
            if len(args) == 3:
                return output(f'Physical {args[2]}: {values[args[2]]}')
            values[args[2]] = args[3]
        elif args[1] == 'dumpsys':
            return output(f"Display: mDisplayId=0\n mRotation=ROTATION_{int(values['rotation']) * 90}")
        elif 'user_rotation' in args:
            values['rotation'] = args[-1]
        writes.append(args)
        return output('')
    with pytest.raises(ValueError, match='auto_repair_display'):
        adb.check_and_repair_display('adb', 'phone', runner=run)
    assert not writes
    adb.check_and_repair_display('adb', 'phone', repair=True, runner=run)
    assert len(writes) == 4 and values == {'size': '720x1280', 'density': '240', 'rotation': '1'}


def test_vendor_flat_inventory_nested_errors_and_isolation(tmp_path, monkeypatch):
    import subprocess
    mumu = emulators.EmulatorAdapter('mumu', tmp_path, tmp_path / 'mumu.exe')
    ld = emulators.EmulatorAdapter('ld', tmp_path, tmp_path / 'ld.exe')
    hidden = []
    def run(command, **kwargs):
        if command[-1] == 'all':
            return output('{"index":2,"adb_port":"16448","adb_host_ip":"localhost","is_android_started":true}')
        if command[-1] == 'list2':
            return output('0,bad,--1,0,1,23,0\n2,valid,123,0,1,34,0')
        if command[-1] == 'hide_window':
            hidden.append(True)
            return output('{"2":{"errcode":-1}}' if len(hidden) == 1 else '{"2":{"errcode":0}}')
        return output('{}')
    monkeypatch.setattr(emulators, 'run_command', run)
    assert mumu.instances()[0].address == '127.0.0.1:16448'
    assert [r.index for r in ld.instances()] == [2]
    mumu.launch(2, headless=True)
    assert len(hidden) == 2
    def timeout(command, **kwargs):
        if command[0] == str(mumu.manager):
            raise subprocess.TimeoutExpired(command, 12)
        return run(command, **kwargs)
    monkeypatch.setattr(emulators, 'run_command', timeout)
    monkeypatch.setattr(emulators, 'adapters', lambda: [mumu, ld])
    assert [(a.vendor, r.index) for a, r in emulators.inventory()] == [('ld', 2)]


@pytest.mark.parametrize('main,render,legacy,expected', [
    ('014A0D58', '1D100E70', None, 0x014A0D58),
    ('01400058', '1D100E70', None, 0x01400058),
    ('00000000', '1D100E70', None, 0x1D100E70),
    (None, None, '125', 125),
])
def test_mumu15_hex_window_handles(tmp_path, monkeypatch, main, render, legacy, expected):
    import json

    adapter = emulators.EmulatorAdapter('mumu', tmp_path, tmp_path / 'MuMuManager.exe')
    metadata = {'index': 0, 'name': 'YYS-001-应用宝', 'adb_host_ip': '127.0.0.1', 'adb_port': 16384,
                'is_android_started': True, 'main_wnd': main, 'render_wnd': render, 'hwnd': legacy}
    monkeypatch.setattr(emulators, 'run_command', lambda *_a, **_kw: output(json.dumps(metadata)))
    instance, = adapter.instances()
    assert (instance.address, instance.hwnd) == ('127.0.0.1:16384', expected)


@pytest.mark.parametrize('usage,expected', [('', None), ('modify [--index 2] [--fps 60]', '--fps')])
def test_ld_fps_help_handles_nonzero_exit(tmp_path, monkeypatch, usage, expected):
    adapter = emulators.EmulatorAdapter('ld', tmp_path, tmp_path / 'ldconsole.exe')
    monkeypatch.setattr(emulators, 'run_command', lambda *_a, **_kw: SimpleNamespace(
        stdout=b'', stderr=usage.encode(), returncode=1))
    assert emulators._ld_fps_option(adapter, 1) == expected
    with pytest.raises(RuntimeError, match='命令失败'):
        adapter.command(['list2'])


@pytest.mark.parametrize('baseline_available', (True, False))
def test_restart_waits_past_old_completed_boot_and_requires_a_ready_new_boot(monkeypatch, baseline_available):
    before = '87a52aba-3302-4864-9877-a42ef1972466'
    after = 'bcfd9f4d-400d-49f9-a24d-005146391ea4'
    polls = [(before, '1'), (after, '0'), (after, '1')]
    responses = []

    def shell(args, **_):
        assert args[:4] == ['adb', '-s', '127.0.0.1:16384', 'shell']
        boot_id, ready = polls[len(responses)]
        if args[4:] == ['cat', '/proc/sys/kernel/random/boot_id']:
            return boot_id
        assert args[4:] == ['getprop', 'sys.boot_completed']
        responses.append(ready)
        return ready

    monkeypatch.setattr(emulators, 'adb', shell)
    monkeypatch.setattr(emulators.time, 'sleep', lambda _: None)
    emulators.wait_for_boot('adb', '127.0.0.1:16384', previous_boot_id=before if baseline_available else '')
    assert responses == ['1', '0', '1']


def test_boot_retries_transient_but_preserves_unauthorized(monkeypatch):
    replies = iter((adb.AdbError('ADB_ERROR', 'error: closed'), adb.AdbError('ADB_ERROR','authorizing'), '1',
                    adb.AdbError('DEVICE_UNAUTHORIZED', 'unauthorized')))
    def call(*args, **kwargs):
        value = next(replies)
        if isinstance(value, Exception):
            raise value
        return value
    monkeypatch.setattr(emulators, 'adb', call)
    monkeypatch.setattr(emulators.time, 'sleep', lambda _: None)
    emulators.wait_for_boot('adb', 'usb')
    with pytest.raises(adb.AdbError, match='UNAUTHORIZED'):
        emulators.wait_for_boot('adb', 'usb')


def test_lease_rejects_replaced_path_and_touches_locked_file(tmp_path, monkeypatch):
    import os
    path = tmp_path / 'lease.lock'
    path.write_bytes(b'0')
    os.utime(path, (1, 1))
    monkeypatch.setattr(bootstrap, '_lease_path', lambda _: path)
    with bootstrap.device_lease('usb'):
        assert path.stat().st_mtime > 1
    monkeypatch.setattr(os.path, 'samestat', lambda a, b: False)
    with pytest.raises(bootstrap.DeviceLeaseBusy):
        with bootstrap.device_lease('usb'):
            pytest.fail('replaced lock granted a lease')


def test_desktop_recovers_only_one_installed_game_when_auto_login_is_enabled(monkeypatch):
    cmds = []
    def run(command, **opts):
        cmds.append(command)
        if 'top' in command:
            return output('ACTIVITY com.android.launcher/.Launcher')
        return output('package:com.netease.onmyoji\npackage:com.android.settings')
    monkeypatch.setattr(adb.subprocess, 'run', run)
    assert bootstrap.resolve_package(Settings(), 'dev', 'adb').device.package == 'com.netease.onmyoji'
    assert cmds[-1][4] == 'monkey'
    defaults = Settings()
    with pytest.raises(RuntimeError):
        bootstrap.resolve_package(replace(defaults, guards=replace(defaults.guards, auto_login=False)), 'dev', 'adb')
    assert sum('monkey' in c for c in cmds) == 1


def test_native_job_deadline_and_two_timeout_transport_repair():
    class Pending:
        done = False
        def wait(self):
            pytest.fail('blocking wait')
    with pytest.raises(adb.AdbError, match='DAEMON_HUNG'):
        adb.wait_job(Pending(), timeout_s=0)
    commands = []
    def run(command, **opts):
        commands.append(command)
        return output('device' if 'get-state' in command and any('start-server' in c for c in commands) else '')
    for expected in (False, True):
        assert adb.repair_transport('adb', '127.0.0.1:16384', runner=run) is expected
    assert [c[1] for c in commands] == ['disconnect', 'connect', '-s', 'devices', 'kill-server', 'start-server',
                                         'connect', '-s']


@pytest.mark.parametrize('stderr,code', [('error: device offline', 'DEVICE_OFFLINE'),
                                         ('device unauthorized', 'DEVICE_UNAUTHORIZED')])
def test_idle_capture_exposes_transport_error_code(tmp_path, stderr, code):
    from yys.console.discovery import adb_idle_capture
    dev = SimpleNamespace(serial='test', adb_path='adb')
    def runner(argv, **opts):
        assert opts['timeout'] > 0 and 'creationflags' in opts
        return SimpleNamespace(returncode=1, stderr=stderr.encode(), stdout=b'')
    with pytest.raises(adb.AdbError) as failure:
        adb_idle_capture(dev, tmp_path, runner=runner)
    assert failure.value.code == code


def test_absent_executable_has_structured_error():
    def missing(*args, **kwargs):
        raise FileNotFoundError()
    with pytest.raises(adb.AdbError) as failure:
        adb.adb(['missing', 'devices'], runner=missing)
    assert failure.value.code == 'ADB_NOT_FOUND'
