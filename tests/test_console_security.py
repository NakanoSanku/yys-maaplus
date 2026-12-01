"""Regression tests for console trust boundaries. All subprocesses are fakes."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.console.config_store import save_raw_toml, prepare_task_settings
from yys.console.safety import active_safety_warnings, require_config_approval
from yys.persistence import Journal, ROSTER_CATALOG_JOURNAL, device_state_root
from yys.settings import load, Settings
from yys.tasks import find_task


@pytest.fixture
def service(tmp_path):
    svc = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    yield svc
    svc.close()


@pytest.mark.parametrize('target', ['../escape.toml', '../escape.txt', 'yys/cli.py', 'approval.console-approval'])
def test_config_api_cannot_read_or_write_non_config_or_outside_files(service, target):
    with TestClient(create_app(service)) as client:
        assert client.get('/api/config', params={'config_file': target}).status_code == 400
        assert client.post('/api/config', json={'config_file': target, 'raw_toml': '', 'confirmed': True}).status_code == 400
        assert client.post('/api/devices', json={'serial': 'fake', 'config_file': target}).status_code == 400


@pytest.mark.parametrize('adb', ['cmd.exe', 'powershell.exe', '../adb.exe', 'adb.cmd', 'adb; echo hi'])
def test_adb_executable_is_validated_before_any_process(service, adb):
    calls = []
    service._discovery_runner = lambda *a, **kw: calls.append(a)
    with TestClient(create_app(service)) as client:
        assert client.post('/api/devices/discover', json={'adb_path': adb}).status_code == 400
        assert client.post('/api/devices', json={'serial': 'fake', 'adb_path': adb}).status_code == 400
        assert client.post('/api/config', json={'patch': {'device': {'adb_path': adb}}, 'confirmed': True}).status_code == 400
    assert calls == []


def test_confirmation_cannot_be_forged_by_truthy_string_and_includes_defaults(service):
    with TestClient(create_app(service)) as client:
        result = client.post('/api/config', json={'raw_toml': '[ultra]\nauto_summon=true\n', 'confirmed': 'false'}).json()
        assert result['requires_confirmation']
        assert 'ultra.auto_summon' in {w['key'] for w in result['warnings']}
        assert not (service.workspace_dir / 'config.toml').exists()


def test_roster_api_uses_device_identity_and_keeps_catalogs_separate(service):
    def discover(command, **kwargs):
        identity = 'mumu-primary' if command[2] in ('primary', 'primary-alias') else 'mumu-secondary'
        return SimpleNamespace(returncode=0, stdout=identity)

    service._discovery_runner = discover
    device = service.add_device({'id': 'first', 'serial': 'primary'})
    service.add_device({'id': 'second', 'serial': 'secondary'})
    catalog = {'updated_at': '2026-11-19T18:00:00+07:00', 'groups': [{'name': '日常', 'teams': ['觉醒']}]}
    root = device_state_root(service.workspace_dir, device['identity'])
    Journal(ROSTER_CATALOG_JOURNAL, root=root).write(catalog)
    service.update_device('first', {'serial': 'primary-alias'})

    with TestClient(create_app(service)) as client:
        assert client.get('/api/devices/first/roster-presets').json() == catalog
        assert client.get('/api/devices/second/roster-presets').json() == {'updated_at': '', 'groups': []}
        assert client.get('/api/devices/missing/roster-presets').status_code == 404


def test_task_defaults_api_reads_only_selected_device_task_options(service, monkeypatch):
    first = service.workspace_dir / 'config.first.toml'
    second = service.workspace_dir / 'config.second.toml'
    raw = ('[awakening]\nkirin="水麒麟"\ndifficulty=9\npreset_enabled=true\npreset="日常/觉醒5s"\n'
           '[sougenbi]\nformation="嗔之阵"\n[qiling]\nmode="member"\n[bond]\nblessing_text="private-test-value"\n')
    first.write_text(raw, encoding='utf-8')
    second.write_text('[awakening]\nkirin="风麒麟"\ndifficulty=2\npreset_enabled=false\nstart_wait_seconds=15\n',
                      encoding='utf-8')
    service.add_device({'id': 'first', 'serial': 'fixture-first', 'config_file': first.name})
    service.add_device({'id': 'second', 'serial': 'fixture-second', 'config_file': second.name})
    events = []
    monkeypatch.setattr(service.broadcaster, 'publish', events.append)

    with TestClient(create_app(service)) as client:
        first_url = '/api/devices/first/task-defaults'
        response = client.get(first_url)
        assert response.status_code == 200
        assert 'private-test-value' not in response.text
        defaults = response.json()['defaults']
        assert defaults['awakening'] == {
            'kirin': '水麒麟', 'difficulty': 9, 'team_preset': '日常/觉醒5s', 'start_wait_seconds': 0,
        }
        assert defaults['sougenbi']['formation'] == '嗔之阵'
        assert defaults['qiling']['mode'] == 'member'
        assert defaults['team']['role'] == 'member' and defaults['team']['create_room'] is False
        assert client.post('/api/devices/first/queue', json={'task': 'qiling', 'options': {'mode': 'single'}}).status_code == 400
        assert client.get('/api/devices/second/task-defaults').json()['defaults']['awakening'] == {
            'kirin': '风麒麟', 'difficulty': 2, 'team_preset': False, 'start_wait_seconds': 15,
        }
        first.write_text(raw.replace('difficulty=9', 'difficulty=8'), encoding='utf-8')
        assert client.get(first_url).json()['defaults']['awakening']['difficulty'] == 8

        change = {'device_id': 'first', 'raw_toml': raw.replace('difficulty=9', 'difficulty=7')}
        assert client.post('/api/config', json=change).json()['requires_confirmation']
        assert events == []
        assert client.post('/api/config', json={**change, 'confirmed': True}).json()['saved']
        assert events == [{'type': 'task_defaults_updated'}]
        assert client.get(first_url).json()['defaults']['awakening']['difficulty'] == 7

        first.write_text('[awakening]\ndifficulty="private-test-value"', encoding='utf-8')
        invalid = client.get(first_url)
        assert invalid.status_code == 400
        assert 'private-test-value' not in invalid.text
        first.unlink()
        assert client.get(first_url).status_code == 400
        assert client.get('/api/devices/missing/task-defaults').status_code == 404


def test_approval_is_bound_to_exact_config_and_inherited_risks(tmp_path):
    path = tmp_path / 'config.toml'
    raw = '[guards]\nauto_login=false\nrestart_on_disconnect=false\n[ultra]\nauto_summon=true\n'
    path.write_text(raw, encoding='utf-8')
    with pytest.raises(ValueError, match='confirmation required'):
        require_config_approval(path, raw, load(path), 'ultra')
    assert save_raw_toml(path, raw)['requires_confirmation']
    assert save_raw_toml(path, raw, confirmed=True)['saved']
    require_config_approval(path, raw, load(path), 'ultra')
    changed = raw + '[team]\nrole="leader"\ncreate_room=true\n'
    path.write_text(changed, encoding='utf-8')
    with pytest.raises(ValueError, match='confirmation required'):
        require_config_approval(path, changed, load(path), 'team')
    # Raw removal of a false flag exposes a risky inherited true default.
    assert 'ultra.auto_summon' in {w['key'] for w in active_safety_warnings(Settings(), 'ultra')}


def test_activity_title_is_checked_even_for_enabled_by_default_monthly():
    with pytest.raises(ValueError, match='page_title'):
        prepare_task_settings(Settings(), find_task('monthly'), 1)


def test_monthly_rejects_genji_and_requires_combat_approval(tmp_path):
    path = tmp_path / 'config.toml'
    raw = ('[guards]\nauto_login=false\nrestart_on_disconnect=false\n'
           '[monthly]\npage_title="测试活动"\npreset_enabled=true\ntimed_exit=true\n')
    path.write_text(raw, encoding='utf-8')
    profile = load(path)
    task = find_task('monthly')
    assert profile.monthly.preset_enabled and profile.monthly.timed_exit
    with pytest.raises(ValueError, match='monthly.enabled'):
        require_config_approval(path, raw, profile, task.key)
    with pytest.raises(ValueError, match='源氏秘造挑战不支持自动挑战'):
        prepare_task_settings(profile, task, 1, options={'page_title': '源氏秘造挑战'})
    with pytest.raises(ValueError, match='disabled by default'):
        disabled = replace(profile, monthly=replace(profile.monthly, enabled=False))
        prepare_task_settings(disabled, task, 1)

def test_device_identity_is_resolved_not_client_supplied_and_bad_update_is_atomic(service):
    service._discovery_runner = lambda *a, **kw: SimpleNamespace(returncode=0, stdout='real-emulator')
    device = service.add_device({'id': 'd1', 'serial': 'alias-a', 'identity': 'forged'})
    assert device['identity'] == 'real-emulator'
    updated = service.update_device('d1', {'identity': 'forged-again'})
    assert updated['identity'] == 'real-emulator'
    with pytest.raises(ValueError):
        service.update_device('d1', {'name': 'mutated', 'serial': ''})
    assert service.list_devices()[0]['name'] == 'alias-a'
    with pytest.raises(ValueError):
        service.update_device('d1', {'safe_mode': 'false'})


@pytest.mark.parametrize('times', [True, 1.5, '2', 0, -1])
def test_queue_does_not_silently_coerce_task_budget(service, times):
    service.add_device({'id': 'd1', 'serial': 'fake'})
    with pytest.raises(ValueError):
        service.enqueue('d1', task='solo', times=times)


def test_queue_options_cannot_smuggle_unvalidated_settings(service):
    service.add_device({'id': 'd1', 'serial': 'fake'})
    with pytest.raises(ValueError, match='options'):
        service.enqueue('d1', task='ultra', options={'auto_summon': True})


def test_local_server_rejects_foreign_origins_and_rebinding_hosts(service):
    from starlette.websockets import WebSocketDisconnect
    with TestClient(create_app(service)) as client:
        assert client.get('/api/snapshot', headers={'Host': 'attacker.example'}).status_code == 400
        assert client.get('/api/snapshot', headers={'Origin': 'https://attacker.example'}).status_code == 403
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/api/ws', headers={'Origin': 'https://attacker.example'}):
                pytest.fail('foreign WebSocket was accepted')


def test_discovery_preserves_the_validated_path_adb_alias(service, monkeypatch):
    import shutil
    monkeypatch.setattr(shutil, 'which', lambda _name: 'C:/external/adb.exe')
    def runner(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout='List of devices attached\nfake device\n' if command[1] == 'devices' else 'HW')
    service._discovery_runner = runner
    group = service.discover()[0]
    assert group['adb_path'] == 'adb'
    device = service.add_device({'serial': group['selected_address'], 'adb_path': group['adb_path']})
    assert device['identity'] == 'HW'


def test_cli_bootstrap_still_acquires_device_lease_before_building(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from yys import bootstrap
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'resolve_device_identity', lambda address, adb: 'HW' if address in ('a', 'b') else address)
    builds = []
    monkeypatch.setattr(bootstrap, '_create_app', lambda *a, **kw: (builds.append(kw), nullcontext(object()))[1])
    with bootstrap.create_app(Settings(), serial='a'):
        with pytest.raises(RuntimeError, match='另一个 live'):
            with bootstrap.create_app(Settings(), serial='b'):
                pytest.fail('alias lease bypass')
        with bootstrap.create_app(Settings(), serial='other'):
            pass
    assert len(builds) == 2


def test_bom_config_roundtrip_uses_settings_load_semantics(tmp_path):
    from yys.console.config_store import read_config_view
    path = tmp_path / 'config.toml'
    path.write_text('[ultra]\nauto_summon=true\n', encoding='utf-8-sig')
    view = read_config_view(path)
    assert not view['validation_error']
    assert save_raw_toml(path, '\ufeff' + view['raw_toml'], confirmed=True)['saved']
    raw = path.read_text(encoding='utf-8')
    require_config_approval(path, raw, load(path), 'ultra')
