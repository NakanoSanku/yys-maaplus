"""Core console unit tests: optional deps CLI, per-device leases, discovery, and config store."""
from __future__ import annotations

import builtins
import json
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from yys import bootstrap
from yys import cli
from yys.console import config_store, discovery


def test_core_cli_works_without_console_optional_deps(monkeypatch, capsys):
    real_import = builtins.__import__

    def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        top = name.split('.', 1)[0]
        if top in ('fastapi', 'uvicorn'):
            raise ImportError(f'No module named {top!r}')
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, '__import__', guarded_import)
    monkeypatch.delitem(sys.modules, 'fastapi', raising=False)
    monkeypatch.delitem(sys.modules, 'uvicorn', raising=False)
    monkeypatch.delitem(sys.modules, 'yys.console.api', raising=False)
    monkeypatch.delitem(sys.modules, 'yys.console.server', raising=False)

    assert cli.main(['list']) == 0
    out_list = capsys.readouterr().out
    assert 'solo' in out_list

    assert cli.main(['doctor']) == 0
    out_doc = capsys.readouterr().out
    assert '离线诊断' in out_doc

    with pytest.raises(SystemExit) as exc_info:
        cli.main(['console'])
    assert exc_info.value.code == 1
    assert 'console' in capsys.readouterr().err


def test_per_device_lease_allows_distinct_devices_and_rejects_aliases(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)

    def fake_runner(cmd, **kwargs):
        serial = cmd[2]
        if serial in ('127.0.0.1:16384', 'emulator-5554'):
            return SimpleNamespace(returncode=0, stdout='MUMU_SERIAL_A\n')
        return SimpleNamespace(returncode=0, stdout='MUMU_SERIAL_B\n')

    id_alias_1 = bootstrap.resolve_device_identity('127.0.0.1:16384', runner=fake_runner)
    id_alias_2 = bootstrap.resolve_device_identity('emulator-5554', runner=fake_runner)
    id_other = bootstrap.resolve_device_identity('127.0.0.1:16416', runner=fake_runner)
    assert id_alias_1 == id_alias_2 == 'MUMU_SERIAL_A'
    assert id_other == 'MUMU_SERIAL_B'

    both_entered = threading.Barrier(2, timeout=2.0)
    errors: list[Exception] = []

    def hold_other():
        try:
            with bootstrap.device_lease(id_other):
                both_entered.wait()
        except Exception as exc:
            errors.append(exc)

    thread = threading.Thread(target=hold_other)
    thread.start()
    with bootstrap.device_lease(id_alias_1):
        both_entered.wait()
        with pytest.raises(RuntimeError, match='另一个 live'):
            with bootstrap.device_lease(id_alias_2):
                pytest.fail('Alias should be rejected while emulator lease is held')
    thread.join(timeout=2.0)
    assert not errors


def test_resolve_device_identity_falls_back_cleanly():
    def offline_runner(cmd, **kwargs):
        return SimpleNamespace(returncode=1, stdout='error: device offline')

    assert bootstrap.resolve_device_identity('127.0.0.1:5555', runner=offline_runner) == '127.0.0.1:5555'


def test_discover_groups_aliases_by_serialno():
    adb_list_out = (
        'List of devices attached\n'
        'emulator-5554          device product:mumu model:MuMu12\n'
        '127.0.0.1:16384        device product:mumu model:MuMu12\n'
        '127.0.0.1:16416        device product:mumu model:MuMu12_2\n'
        '127.0.0.1:16448        offline\n'
    )

    def fake_runner(cmd, **kwargs):
        if cmd[1] == 'devices':
            return SimpleNamespace(returncode=0, stdout=adb_list_out)
        serial = cmd[2]
        if serial in ('emulator-5554', '127.0.0.1:16384'):
            return SimpleNamespace(returncode=0, stdout='HW_SERIAL_1\n')
        if serial == '127.0.0.1:16416':
            return SimpleNamespace(returncode=0, stdout='HW_SERIAL_2\n')
        return SimpleNamespace(returncode=1, stdout='')

    groups = discovery.discover_devices(runner=fake_runner)
    assert len(groups) == 2
    by_id = {g.identity: g for g in groups}
    assert set(by_id['HW_SERIAL_1'].addresses) == {'127.0.0.1:16384', 'emulator-5554'}
    assert by_id['HW_SERIAL_1'].selected_address == '127.0.0.1:16384'
    assert by_id['HW_SERIAL_2'].addresses == ['127.0.0.1:16416']


def test_discovery_reconnects_running_mumu_instances_and_refreshes_after_a_port_change():
    primary, second, new_second = ('127.0.0.1:16384', '127.0.0.1:16416', '127.0.0.1:16503')
    unauthorized = '127.0.0.1:16448'
    mumu = {primary, second, unauthorized}
    states = {primary: 'offline', 'emulator-5554': 'device', 'usb-phone': 'device', unauthorized: 'unauthorized'}
    changes = []

    def adb_runner(cmd, **kwargs):
        if cmd[1] == 'devices':
            return SimpleNamespace(returncode=0, stdout='\n'.join(f'{addr} {state}' for addr, state in states.items()))
        if cmd[1] in ('connect', 'disconnect'):
            action, addr = cmd[1:3]
            changes.append((action, addr))
            if action == 'connect':
                states[addr] = 'device'
            else:
                states.pop(addr)
            return SimpleNamespace(returncode=0, stdout='')
        identity = 'MAIN' if cmd[2] in ('emulator-5554', primary) else f'identity-{cmd[2]}'
        return SimpleNamespace(returncode=0, stdout=identity)

    by_id = {group.identity: group for group in discovery.discover_devices(runner=adb_runner, mumu_finder=lambda: mumu)}
    assert by_id['MAIN'].addresses == [primary, 'emulator-5554']
    assert by_id[f'identity-{second}'].addresses == [second]
    assert by_id['identity-usb-phone'].addresses == ['usb-phone']
    assert changes == [('disconnect', primary), ('connect', primary), ('connect', second)]

    mumu.remove(second)
    mumu.add(new_second)
    states.pop(second)
    changes.clear()
    results = discovery.discover_devices(runner=adb_runner, mumu_finder=lambda: mumu)
    assert {addr for group in results for addr in group.addresses} == {primary, new_second, 'emulator-5554', 'usb-phone'}
    assert changes == [('connect', new_second)]


def test_mumu_manager_only_reports_ready_loopback_adb_endpoints(tmp_path, monkeypatch):
    manager = tmp_path / 'MuMuManager.exe'
    monkeypatch.setattr(discovery, '_find_mumu_manager', lambda: manager)

    def runner(cmd, **kwargs):
        assert cmd == [str(manager), 'info', '-v', 'all']
        return SimpleNamespace(returncode=0, stdout='''{
          "0": {"is_android_started": true, "adb_host_ip": "127.0.0.1", "adb_port": 16384},
          "1": {"is_android_started": false, "adb_host_ip": "127.0.0.1", "adb_port": 16416},
          "2": {"is_android_started": true, "adb_host_ip": "192.0.2.1", "adb_port": 16448},
          "3": {"is_android_started": true, "adb_host_ip": "127.0.0.1", "adb_port": true}
        }''')

    monkeypatch.setattr(discovery.subprocess, 'run', runner)
    assert discovery._find_mumu_adb_addresses() == {'127.0.0.1:16384'}


def test_config_validation_accepts_bom_and_reports_the_real_source_without_creating_files(tmp_path):
    config = tmp_path / 'missing' / 'device.toml'
    settings = config_store.validate_toml_text(
        '\ufeff[foster]\nstrategy = "taiko_only"\nread_only = true\n', config,
    )
    assert settings.foster.strategy == 'taiko_only'
    assert settings.explicit_keys == {'foster.strategy'}
    with pytest.raises(ValueError) as error:
        config_store.validate_toml_text('[foster]\nstrategy = "unknown"\n', config)
    assert str(config) in str(error.value)
    assert not config.parent.exists()


def test_config_store_validates_backs_up_and_guards_risky_switches(tmp_path):
    cfg = tmp_path / 'config.toml'
    initial_view = config_store.read_config_view(cfg)
    assert initial_view['exists'] is False
    assert 'device' in initial_view['settings']

    # Invalid TOML must fail without creating config or .bak
    with pytest.raises(Exception):
        config_store.save_raw_toml(cfg, '[unknown_section]\nfoo = 1\n')
    assert not cfg.exists()

    first_toml = (
        '[device]\nserial = "127.0.0.1:16384"\npackage = "com.netease.onmyoji"\n\n'
        '[guards]\nauto_login = false\nauto_confirm_kicked = false\n\n'
        '[exploration]\ntimes = 5\n'
    )
    res1 = config_store.save_raw_toml(cfg, first_toml, confirmed=True)
    assert res1['saved'] is True
    assert not (tmp_path / 'config.toml.bak').exists()

    # Risky toggle (auto_login false -> true) requires confirmation
    risky_patch = {'guards': {'auto_login': True}}
    res_unconfirmed = config_store.save_raw_toml(cfg, config_store.render_form_patch(cfg, risky_patch), confirmed=False)
    assert res_unconfirmed['saved'] is False
    assert res_unconfirmed['requires_confirmation'] is True
    keys = {w['key'] for w in res_unconfirmed['warnings']}
    assert 'guards.auto_login' in keys
    assert 'auto_login = false' in cfg.read_text(encoding='utf-8')

    # Confirmed write saves .bak with previous content
    res_confirmed = config_store.save_raw_toml(cfg, config_store.render_form_patch(cfg, risky_patch), confirmed=True)
    assert res_confirmed['saved'] is True
    assert Path(res_confirmed['backup_path']).read_text(encoding='utf-8') == first_toml
    assert 'auto_login = true' in cfg.read_text(encoding='utf-8')


def test_mumu_aliases_share_identity_through_android_id():
    # Live 2026-11-14 MuMu: serialno props are empty, get-serialno echoes the queried address,
    # android_id is identical through both aliases of one instance.
    def mumu_runner(cmd, **kwargs):
        serial = cmd[2]
        if cmd[3:] == ['get-serialno']:
            return SimpleNamespace(returncode=0, stdout=serial + '\n')
        if cmd[3:5] == ['shell', 'getprop']:
            return SimpleNamespace(returncode=0, stdout='\n')
        if cmd[3:] == ['shell', 'settings', 'get', 'secure', 'android_id']:
            same_instance = serial in ('127.0.0.1:16384', 'emulator-5554')
            return SimpleNamespace(returncode=0, stdout=('68b89b69fba6a5b1' if same_instance else '0123456789abcdef') + '\n')
        return SimpleNamespace(returncode=1, stdout='')

    first = bootstrap.resolve_device_identity('127.0.0.1:16384', runner=mumu_runner)
    second = bootstrap.resolve_device_identity('emulator-5554', runner=mumu_runner)
    other = bootstrap.resolve_device_identity('127.0.0.1:16416', runner=mumu_runner)
    assert first == second == 'android:68b89b69fba6a5b1'
    assert other == 'android:0123456789abcdef'
