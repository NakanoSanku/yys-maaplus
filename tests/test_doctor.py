"""Offline installation checks with isolated imports and fake ADB commands."""

import json
import subprocess
import sys
from types import SimpleNamespace


def test_cli_and_console_discovery_still_load_without_cryptography(tmp_path):
    (tmp_path / 'config.toml').write_text('', encoding='utf-8')
    script = '''
import sys

sys.modules['cryptography'] = None
from yys import cli
from yys.console import discovery
assert 'yys.console.service' not in sys.modules

try:
    cli.main(['--help'])
except SystemExit as error:
    assert error.code == 0
else:
    raise AssertionError('expected argparse help')

assert cli.main(['doctor']) == 0
assert cli.main(['smoke', '--offline', '--output', 'smoke.json']) == 0
assert cli.main(['tasks']) == 0
from yys.console import ConsoleService
from yys.console.service import ConsoleService as DirectConsoleService
assert ConsoleService is DirectConsoleService

from yys import backup_crypto
try:
    backup_crypto.encrypt(b'private backup', 'password')
except RuntimeError as error:
    assert 'uv sync' in str(error)
else:
    raise AssertionError('backup encryption must require cryptography')

with open('invalid.yyspack', 'wb') as file:
    file.write(b'pack')
for args in (
    ['pack', 'verify', 'invalid.yyspack'],
    ['pack', 'sign', '--key', 'private.pem', '--id', 'test', '--version', 'v1',
     '--title', 'test', '--kind', 'quiz', 'test.yyspack', 'questions.json'],
):
    try:
        cli.main(args)
    except SystemExit as error:
        assert error.code == 1
    else:
        raise AssertionError('pack operations must require cryptography')
'''
    result = subprocess.run([sys.executable, '-X', 'utf8', '-c', script], cwd=tmp_path, capture_output=True,
                            text=True, encoding='utf-8', timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    assert '[警告] cryptography 不可用' in result.stdout
    assert result.stderr.count('uv sync') == 2


def test_doctor_uses_bundled_adb_and_falls_back_to_default_window_rotation(tmp_path, monkeypatch, capsys):
    from maa.toolkit import Toolkit
    from yys import adb, doctor, emulators

    monkeypatch.setattr(Toolkit, 'find_adb_devices', lambda: [])
    monkeypatch.setattr(doctor, 'which', lambda _path: None)
    adb_path = tmp_path / 'MuMuPlayer' / 'nx_main' / 'adb.exe'
    wrong_adb = tmp_path / 'other' / 'adb.exe'
    monkeypatch.setattr(emulators, 'installed_adbs', lambda: [wrong_adb, adb_path])

    address = '127.0.0.1:16384'
    commands = []

    def run(argv, **options):
        commands.append(argv)
        assert options['check'] is True
        if argv[0] == str(wrong_adb):
            assert argv[1:] == ['devices', '-l']
            return SimpleNamespace(stdout='List of devices attached\nother\tdevice\n')
        assert argv[0] == str(adb_path)
        if argv[1:] == ['devices', '-l']:
            return SimpleNamespace(stdout=f'List of devices attached\n{address}\tdevice product:mumu\n')
        assert argv[1:4] == ['-s', address, 'shell']
        output = {
            ('wm', 'size'): 'Physical size: 1280x720',
            ('wm', 'density'): 'Physical density: 240',
            ('dumpsys', 'input'): 'No SurfaceOrientation for this input reader',
            ('dumpsys', 'window', 'displays'): (
                'Display: mDisplayId=2\n  mRotation=ROTATION_0\n'
                'Display: mDisplayId=0\n  mCurrentRotation=ROTATION_90\n'
            ),
        }
        return SimpleNamespace(stdout=output[tuple(argv[4:])])

    monkeypatch.setattr(adb, 'run_command', run)
    assert doctor.doctor(address) == 0
    assert commands[-1][-3:] == ['dumpsys', 'window', 'displays']
    report = capsys.readouterr().out
    assert f'[通过] ADB {adb_path} {address}' in report
    assert '[通过] 分辨率 Physical size: 1280x720' in report
    assert '[通过] DPI Physical density: 240' in report
    assert '[通过] 屏幕方向 mCurrentRotation=ROTATION_90' in report


def test_doctor_labels_roster_findings_by_device_and_deduplicates_shared_config(tmp_path, capsys):
    from yys.doctor import doctor

    config = tmp_path / 'config.toml'
    config.write_text('[solo]\npreset_enabled=true\npreset="日常/主队"', encoding='utf-8')
    console = tmp_path / '.maaplus' / 'console'
    console.mkdir(parents=True)
    profiles = {key: {'config_file': 'config.toml'} for key in ('main', 'other')}
    (console / 'devices.json').write_text(json.dumps({'devices': [
        {'id': 'alpha', 'identity': 'fake-a', 'name': '模拟器甲', 'accounts': profiles},
        {'id': 'beta', 'identity': 'fake-b', 'name': '模拟器乙', 'accounts': profiles},
    ]}), encoding='utf-8')

    assert doctor(config=config) == 0
    report = capsys.readouterr().out
    assert report.count('队伍预设 · 模拟器甲 · 设备配置 · solo · 日常/主队') == 1
    assert report.count('队伍预设 · 模拟器乙 · 设备配置 · solo · 日常/主队') == 1


def test_doctor_targets_one_registered_device_across_aliases_and_unreadable_graphics(tmp_path, monkeypatch, capsys):
    from datetime import datetime, timedelta, timezone
    from maa.toolkit import Toolkit
    from yys import adb, doctor, emulators
    from yys.console.history_index import connection, put

    config = tmp_path / 'config.toml'
    config.write_text('[solo]\npreset_enabled=true\npreset="其他设备/预设"', encoding='utf-8')
    (tmp_path / 'role.toml').write_text('[solo]\npreset_enabled=true\npreset="当前账号/预设"', encoding='utf-8')
    console = tmp_path / '.maaplus/console'
    console.mkdir(parents=True)
    (console / 'devices.json').write_text(json.dumps({'devices': [
        {'id': 'target', 'name': '目标模拟器', 'serial': '\u0020LOCALHOST:16384 ', 'identity': 'fake-target',
         'accounts': {'active': {'config_file': 'role.toml'}}},
        {'id': 'other', 'name': '其他模拟器', 'serial': '127.0.0.1:16416', 'identity': 'fake-other'},
    ]}), encoding='utf-8')
    with connection(tmp_path) as database:
        for device in ('target', 'other'):
            put(database, 'run_dir', {'id': 'run-' + device, 'run_id': device, 'device_id': device,
                'finished_at': (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
                'anomalies': [{'type': 'VIEWPORT_3D_BLACK', 'count': 2}]})
    address = '127.0.0.1:16384'
    calls = []

    def graphics(index):
        calls.append(index)
        raise PermissionError('图形配置暂不可读')

    adapter = SimpleNamespace(vendor='mumu', graphics=graphics)
    instance = emulators.Instance('mumu', 0, '目标模拟器', address, True)
    monkeypatch.setattr(emulators, 'inventory', lambda: [(adapter, instance)])
    monkeypatch.setattr(Toolkit, 'find_adb_devices', lambda: [])
    monkeypatch.setattr(doctor, 'which', lambda _: 'stub-adb')

    def probe(argv, **_):
        if argv[1:] == ['devices', '-l']:
            return SimpleNamespace(stdout=f'{address}\tdevice\n127.0.0.1:16416\tdevice\n')
        assert argv[1:4] == ['-s', address, 'shell']
        return SimpleNamespace(stdout='SurfaceOrientation: 1')

    monkeypatch.setattr(adb, 'run_command', probe)
    assert doctor.doctor('localhost:16384', config) == 0
    report = capsys.readouterr().out
    assert calls == [0] and '[通过] ADB stub-adb 127.0.0.1:16384' in report
    assert '队伍预设 · 目标模拟器 · 设备配置 · solo · 当前账号/预设' in report
    assert '无法读取模拟器图形配置 · 目标模拟器' in report
    assert '渲染历史 · 目标模拟器' in report
    assert '其他模拟器' not in report and '其他设备/预设' not in report


def test_mcp_doctor_checks_workspace_even_when_loading_the_packaged_example(tmp_path, monkeypatch):
    from yys import mcp_server

    workspace = tmp_path / 'workspace'
    console = workspace / '.maaplus/console'
    console.mkdir(parents=True)
    install = tmp_path / 'installed'
    install.mkdir()
    example = install / 'config.example.toml'
    example.write_text('', encoding='utf-8')
    monkeypatch.setattr(mcp_server, 'example_config', lambda: example)
    (workspace / 'target.toml').write_text('[solo]\npreset_enabled=true\npreset="当前工作区/预设"', encoding='utf-8')
    (console / 'devices.json').write_text(json.dumps({'devices': [
        {'id': 'target', 'name': '工作区模拟器', 'serial': 'fake', 'config_file': 'target.toml'},
    ]}), encoding='utf-8')

    result = mcp_server.ConsoleBridge(workspace, 17820, allow_control=False).call('run_doctor', {})
    assert result['passed']
    assert f'{workspace / ".maaplus"} 所在磁盘' in result['report']
    assert '队伍预设 · 工作区模拟器 · 设备配置 · solo · 当前工作区/预设' in result['report']
    assert f'{install / ".maaplus"} 所在磁盘' not in result['report']
