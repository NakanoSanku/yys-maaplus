"""Backup transport and restore tests using only isolated workspaces and fake devices."""

from base64 import b64encode
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fastapi.testclient import TestClient
import pytest

from yys.console import backup
from yys.backup_crypto import decrypt
from yys.console.api import create_app
from yys.console.models import DeviceConfig, QueueItem, ScheduleRule, read_json, write_json
from yys.console.service import ConsoleService


NOW = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
TOML = b'# Synthetic configuration\n[device]\nserial = "backup-test"\n'
ZIP_HEADERS = {'Content-Type': 'application/zip'}


def encode(value):
    return json.dumps(value, ensure_ascii=False).encode('utf-8')


def make_zip(files, *, with_secrets=False, version=1, checksums=None):
    data = {name: value if isinstance(value, bytes) else encode(value) for name, value in files.items()}
    manifest = {'format_version': version, 'exported_at': NOW.isoformat(), 'secrets_included': with_secrets,
                'files': {name: sha256(value).hexdigest() for name, value in data.items()}}
    if checksums is not None:
        manifest['files'] = checksums
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', encode(manifest))
        for name, value in data.items():
            # Keep original spellings on Windows so backslashes reach the archive reader.
            entry = ZipInfo(name)
            entry.filename = name
            archive.writestr(entry, value, ZIP_DEFLATED)
    return output.getvalue()


def upload(client, files, *, dry_run=False, mode='merge', categories=None, secrets=False):
    params = [('dry_run', str(dry_run).lower()), ('mode', mode)]
    params.extend(('categories', category) for category in categories or [])
    response = client.post('/api/backup/import', params=params, headers=ZIP_HEADERS,
                           content=make_zip(files, with_secrets=secrets))
    assert response.status_code == 200, response.text
    return response.json()


def device(device_id, **overrides):
    return {'id': device_id, 'serial': f'synthetic-{device_id}', 'name': device_id, **overrides}


def schedule(rule_id, device_id='a', **overrides):
    return {'id': rule_id, 'name': rule_id, 'device_id': device_id, 'target_key': 'mail', 'auto_start': False, **overrides}


def preset(preset_id, task='mail', **overrides):
    return {'id': preset_id, 'name': preset_id, 'items': [{'task': task}], **overrides}


def make_service(root):
    def forbidden(*args, **kwargs):
        raise AssertionError('Backup must not query ADB')

    return ConsoleService(root, start_scheduler=False, clock=lambda: NOW, discovery_runner=forbidden)


def zip_content(content):
    with ZipFile(BytesIO(content)) as archive:
        values = {name: archive.read(name) for name in archive.namelist()}
    return json.loads(values.pop('manifest.json')), values


def workspace_files(root):
    return {path.relative_to(root): path.read_bytes() for path in root.rglob('*') if path.is_file()}


@pytest.fixture
def console(tmp_path):
    svc = make_service(tmp_path)
    with TestClient(create_app(svc, owns_service=True)) as client:
        yield client, svc


def test_export_uses_configuration_snapshot_and_removes_runtime(tmp_path):
    state = tmp_path / '.maaplus/console'
    write_json(state / 'devices.json', {'devices': [device('a', identity='machine-identity', last_error='run-error')]})
    (tmp_path / 'config.toml').write_bytes(TOML)
    svc = make_service(tmp_path)
    with TestClient(create_app(svc, owns_service=True, lan=True)) as client:
        svc.save_preset('测试方案', [{'task': 'mail'}], preset_id='p')
        svc.enqueue('a', task='mail')
        svc.upsert_schedule(schedule('s'))
        with svc.scheduler.locked_rules() as rules:
            rules['s'].last_run_at = NOW.isoformat()
            rules['s'].missed_reason = 'run-miss'
            rules['renewal-a-foster'] = ScheduleRule('renewal-a-foster', '按倒计时', 'a', kind='once', target_key='foster')
        svc._completions['runtime'] = {'marker': 'runtime-completion'}
        svc._manual_holds['a'] = {'run_id': 'manual-hold'}
        svc._schedule_retry_counts['runtime'] = 2
        svc._plan_runs['runtime'] = {'marker': 'runtime-plan'}
        for name in ('history.json', 'queue-progress.json', 'cleanup.json', 'auth.json'):
            (state / name).write_text('DO NOT ARCHIVE', encoding='utf-8')
        for name in ('runs/run/log.jsonl', 'captures/screenshot.png', 'leases/lease.lock', 'state/daily.json',
                     'feedback/report.zip', 'console/backup-before-import-early/notifications.json'):
            path = tmp_path / '.maaplus' / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b'DO NOT ARCHIVE')
        (tmp_path / 'config.toml.console-approval').write_text('AUTH-STATE', encoding='utf-8')
        write_json(state / 'devices.json', {'devices': []})  # The exporter must use the live device model.

        response = client.get('/api/backup/export')
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        assert response.headers['content-disposition'].startswith('attachment; filename="yys-maaplus-backup-')
        manifest, files = zip_content(response.content)
        assert manifest['format_version'] == 1 and manifest['exported_at'] and manifest['app_version']
        assert files.keys() == set(backup.FILES.values()) | {'task_configs/a.toml'}
        assert manifest['files'] == {name: sha256(value).hexdigest() for name, value in files.items()}
        assert files['task_configs/a.toml'] == TOML
        assert json.loads(files['devices.json']) == [device('a', adb_path='adb', enabled=True, safe_mode=False, queue_loop=False)]
        assert '测试方案' in {p['name'] for p in json.loads(files['presets.json'])}
        rules = json.loads(files['schedules.json'])
        assert [r['id'] for r in rules] == ['s']
        assert {'last_run_at', 'next_run_at', 'missed_reason', 'last_error', 'retry_revision'}.isdisjoint(rules[0])
        text = b''.join(files.values())
        for marker in (b'DO NOT ARCHIVE', b'AUTH-STATE', b'machine-identity', b'runtime-completion',
                       b'runtime-plan', b'manual-hold', b'run-error', b'run-miss'):
            assert marker not in text


@pytest.mark.parametrize('settings', [
    {'provider': 'wxpusher', 'enabled': True, 'token': 'SYNTHETIC_TOKEN', 'uid': 'SYNTHETIC_UID'},
    {'provider': 'webhook', 'enabled': True, 'url': 'https://example.invalid/SYNTHETIC_URL',
     'headers': {'Authorization': 'SYNTHETIC_HEADER'}},
])
def test_push_export_redaction(console, settings):
    client, svc = console
    svc.notifications.save(settings)
    manifest, files = zip_content(client.get('/api/backup/export').content)
    assert manifest['secrets_included'] is False
    assert {'token', 'uid', 'url', 'headers'}.isdisjoint(json.loads(files['notifications.json']))
    assert client.get('/api/backup/export?include_secrets=true').status_code == 400
    password = 'offline-test-password'
    protected = client.post('/api/backup/export', json={'include_secrets': True, 'password': password})
    assert protected.status_code == 200 and '.yysbak' in protected.headers['content-disposition']
    manifest, files = zip_content(decrypt(protected.content, password))
    assert manifest['secrets_included'] is True
    assert json.loads(files['notifications.json']) == svc.notifications.config_snapshot().storage_values()


def test_dry_run_no_disk_or_memory_writes(console):
    client, svc = console
    before = workspace_files(svc.workspace_dir)
    result = upload(client, {'devices.json': [device('a', adb_path='missing/adb.exe')],
                             'task_configs/a.toml': TOML, 'ui-config.json': {'guide_enabled': False}}, dry_run=True)
    assert result['dry_run'] and result['categories']['devices']['added'] == 1
    assert any('ADB 路径在本机不存在' in warning for warning in result['warnings'])
    assert workspace_files(svc.workspace_dir) == before
    assert svc.list_devices() == [] and svc.pool.all_snapshots() == {}


def test_merge_replace_and_category_selection(console):
    client, svc = console
    upload(client, {'devices.json': [device('a'), device('local')], 'presets.json': [preset('p'), preset('local')],
                    'schedules.json': [schedule('s')], 'task_configs/a.toml': TOML})
    svc.enqueue('a', task='mail')
    queue = svc.get_queue('a')
    generation = svc._progress_generation
    files = {'devices.json': [device('a', name='新名称'), device('b')],
             'presets.json': [preset('p', rounds=4)], 'schedules.json': [], 'ui-config.json': {'tips_enabled': False}}
    result = upload(client, files, categories=['devices', 'presets', 'schedules'])
    assert result['categories']['devices']['skipped'] == 1
    assert result['categories']['devices']['added'] == 1 and result['conflicts']
    assert svc._devices['a'].name == 'a' and svc._presets['p'].rounds == 1
    assert svc.get_ui_config()['tips_enabled'] is True

    removed_presets = len(set(svc._presets) - {row['id'] for row in files['presets.json']})
    result = upload(client, files, mode='replace', categories=['devices', 'presets', 'schedules'])
    assert result['categories']['devices']['overwritten'] == 2 and result['categories']['devices']['removed'] == 1
    assert result['categories']['presets']['removed'] == removed_presets and result['categories']['schedules']['removed'] == 1
    assert svc._devices['a'].name == '新名称' and set(svc.pool.all_snapshots()) == {'a', 'b'}
    assert svc._presets['p'].rounds == 4 and svc.list_schedules()['rules'] == []
    assert svc.get_queue('a') == queue
    assert read_json(svc._queues_path, {})['progress_generation'] == generation
    assert svc.get_config(device_id='a')['exists']


def test_archive_options_in_request_body(console):
    client, svc = console
    upload(client, {'ui-config.json': {'guide_enabled': False}})
    content = make_zip({'ui-config.json': {'guide_enabled': True}, 'devices.json': [device('a')]})
    response = client.post('/api/backup/import', json={'archive': b64encode(content).decode(),
                                                     'mode': 'replace', 'categories': ['ui']})
    assert response.status_code == 200, response.text
    assert response.json()['categories']['ui']['overwritten'] == 1
    assert svc.get_ui_config()['guide_enabled'] is True and not svc.list_devices()


@pytest.mark.parametrize('name', ['../devices.json', '/devices.json', 'C:/devices.json',
                                  'task_configs\\a.toml', 'task_configs/a..b.toml', 'history.json', 'task_configs/a.ini'])
def test_rejects_unsafe_or_unknown_archive_entries(console, name):
    client, svc = console
    response = client.post('/api/backup/import', content=make_zip({name: []}), headers=ZIP_HEADERS)
    assert response.status_code == 400
    assert '文件' in response.json()['detail'] and svc.list_devices() == []


@pytest.mark.parametrize('checksums, message', [({}, '文件清单不一致'), ({'devices.json': '0' * 64}, 'SHA-256')])
def test_manifest_must_list_and_hash_exact_files(console, checksums, message):
    client, _ = console
    response = client.post('/api/backup/import?dry_run=true', content=make_zip({'devices.json': []}, checksums=checksums),
                           headers=ZIP_HEADERS)
    assert response.status_code == 400 and message in response.json()['detail']


def test_rejects_expansion_and_entry_limit(console):
    client, _ = console
    for content, message in (
        (make_zip({'task_configs/a.toml': b' ' * backup.MAX_EXPANDED_BYTES}), '解压后不得超过'),
        (make_zip({f'task_configs/{i}.toml': b'' for i in range(backup.MAX_ENTRIES)}), '最多 2000'),
    ):
        response = client.post('/api/backup/import', content=content, headers=ZIP_HEADERS)
        assert response.status_code == 400 and message in response.json()['detail']


@pytest.mark.parametrize('version, message', [(0, '过旧'), (2, '高于'), (True, '有效的格式版本号')])
def test_rejects_unsupported_versions(console, version, message):
    client, _ = console
    response = client.post('/api/backup/import', content=make_zip({}, version=version), headers=ZIP_HEADERS)
    assert response.status_code == 400 and message in response.json()['detail']


def test_skips_invalid_items_and_keeps_machine_identity_local(console):
    client, svc = console
    upload(client, {'devices.json': [device('a'), device('b')], 'presets.json': [preset('p')], 'task_configs/a.toml': TOML})
    result = upload(client, {
        'devices.json': [device('a', safe_mode='yes'), device('b', adb_path='other.exe'),
                         device('c', identity='foreign', last_error='foreign', worker={'state': 'paused'},
                                config_file='pyproject.toml')],
        'presets.json': [preset('p', 'removed_task'), preset('valid')],
        'schedules.json': [schedule('unknown-task', target_key='removed_task'), schedule('ok', 'c'),
                           schedule('wrong-device', 'missing'), schedule('bad-times', 'c', times=True)],
        'task_configs/a.toml': b'[device]\nbogus = true', 'task_configs/c.toml': TOML,
        'ui-config.json': {'guide_enabled': 'no'}, 'notifications.json': {'enabled': 'no', 'token': 'SYNTHETIC'},
    }, mode='replace')
    expected_skips = {'devices': 2, 'presets': 1, 'schedules': 3, 'ui': 1, 'notifications': 1, 'task_configs': 1}
    assert {key: value['skipped'] for key, value in result['categories'].items()} == expected_skips
    assert any('预设' in warning and 'removed_task' in warning for warning in result['warnings'])
    assert any('定时' in warning and 'unknown-task' in warning for warning in result['warnings'])
    assert svc._devices['c'].identity == svc._devices['c'].last_error == ''
    assert svc.pool.get('c').status_snapshot()['state'] == 'idle'
    assert svc.get_config(device_id='a')['raw_toml'].encode() == TOML
    assert svc.get_config(device_id='c')['raw_toml'].encode() == TOML
    assert not (svc.workspace_dir / 'pyproject.toml').exists()
    assert {rule['id'] for rule in svc.list_schedules()['rules']} == {'ok'}


@pytest.mark.parametrize('state', ['starting', 'running', 'pausing', 'paused', 'stopping'])
def test_rejects_import_with_active_workers(console, monkeypatch, state):
    client, svc = console
    monkeypatch.setattr(svc.pool, 'all_snapshots', lambda: {'a': {'state': state}})
    for query in ('', '?dry_run=true'):
        response = client.post(f'/api/backup/import{query}', headers=ZIP_HEADERS, content=make_zip({}))
        assert response.status_code == 409 and '请先停止任务' in response.json()['detail']


def test_write_failure_rolls_back_new_files_replacements_and_deletions(console, monkeypatch):
    client, svc = console
    upload(client, {'devices.json': [device('a'), device('b'), device('c')], 'schedules.json': [schedule('old')],
                    'task_configs/a.toml': TOML, 'task_configs/b.toml': TOML})
    before = workspace_files(svc.workspace_dir)
    state_before = svc.snapshot()
    writer = backup.atomic_write_text

    def fail_last(path, text):
        if path == svc.scheduler.path:
            raise OSError('synthetic write failure')
        writer(path, text)

    monkeypatch.setattr(backup, 'atomic_write_text', fail_last)
    response = client.post('/api/backup/import?mode=replace', headers=ZIP_HEADERS, content=make_zip({
        'devices.json': [device('a', name='替换'), device('b'), device('c')],
        'presets.json': [preset('p')], 'schedules.json': [schedule('new')],
        'task_configs/a.toml': b'[device]\nserial = "changed"', 'task_configs/c.toml': TOML,
    }))
    assert response.status_code == 500 and '已恢复原配置' in response.json()['detail']
    after = workspace_files(svc.workspace_dir)
    original = {path: data for path, data in after.items() if not any(
        part.startswith('backup-before-import-') and path not in before for part in path.parts)}
    assert original == before and svc.snapshot() == state_before
    rollback_copies = [path for path in after.keys() - before.keys() if path.name == 'import-journal.json']
    assert len(rollback_copies) == 1
    journal = json.loads(after[rollback_copies[0]])['files']
    assert f'{svc._devices["b"].config_file}' in journal and journal[svc._devices['c'].config_file] is False


def test_worker_sync_failure_restores_scheduler_and_devices(console, monkeypatch):
    client, svc = console
    upload(client, {'devices.json': [device('a')], 'schedules.json': [schedule('old')]})
    snapshot = svc.snapshot()
    files = svc._devices_path.read_bytes(), svc.scheduler.path.read_bytes()
    sync = svc.pool.sync_devices

    def fail_new_workers(devices):
        if any(dev.id == 'new' for dev in devices):
            raise RuntimeError('Synthetic worker initialization failure')
        sync(devices)

    monkeypatch.setattr(svc.pool, 'sync_devices', fail_new_workers)
    response = client.post('/api/backup/import?mode=replace', headers=ZIP_HEADERS, content=make_zip({
        'devices.json': [device('new')], 'schedules.json': [schedule('new', 'new')],
    }))
    assert response.status_code == 500
    assert files == (svc._devices_path.read_bytes(), svc.scheduler.path.read_bytes())
    assert svc.snapshot() == snapshot and set(svc.pool.all_snapshots()) == {'a'}


def test_redacted_restore_merges_nonsecret_values_and_preserves_credentials(console, caplog):
    client, svc = console
    svc.notifications.save({'provider': 'pushplus', 'enabled': True, 'token': 'SYNTHETIC_KEEP'})
    files = {'notifications.json': {'provider': 'pushplus', 'enabled': True, 'on_success': False,
                                    'token': 'SYNTHETIC_MUST_IGNORE'}}
    with caplog.at_level('INFO', logger='uvicorn.error'):
        result = upload(client, files)
    assert result['categories']['notifications']['overwritten'] == 1
    current = svc.notifications.config_snapshot()
    assert current.enabled and not current.on_success and current.token == 'SYNTHETIC_KEEP'
    assert '消息推送新增 0、覆盖 1、跳过 0' in caplog.text and 'SYNTHETIC' not in caplog.text

    svc.notifications.path.unlink()
    result = upload(client, {'notifications.json': {'provider': 'webhook', 'enabled': True}})
    current = svc.notifications.config_snapshot()
    assert not current.enabled and current.provider == 'webhook' and not current.url
    assert any('缺少所需凭证' in warning for warning in result['warnings'])
    assert client.get('/api/notifications').json()['url_origin'] == ''


def test_backup_is_for_local_admin_only(tmp_path):
    service = make_service(tmp_path)
    app = create_app(service, owns_service=True, lan=True, lan_ips=['192.168.1.10'])
    with TestClient(app, base_url='http://192.168.1.10', client=('192.168.1.20', 53000)) as client:
        assert client.post('/api/auth/pair', json={'token': app.state.lan_auth.pairing_token}).status_code == 200
        assert client.get('/api/backup/export?include_secrets=true').status_code == 403
        for query in ('', '?dry_run=true'):
            assert client.post(f'/api/backup/import{query}', content=make_zip({}), headers=ZIP_HEADERS).status_code == 403


def test_export_import_round_trip_to_fresh_workspace(tmp_path):
    from base64 import b64encode

    password = 'offline-test-password'
    payloads = {'devices.json': [device('a', safe_mode=True, adb_path='synthetic/tools/adb.exe')],
                'presets.json': [preset('plan', rounds=3, rest=True)],
                'schedules.json': [schedule('rule', target_type='preset', target_key='plan', retry_limit=2)],
                'ui-config.json': {'tips_enabled': False}, 'task_configs/a.toml': TOML,
                'notifications.json': {'provider': 'wxpusher', 'enabled': True, 'uid': 'SYNTHETIC_ID',
                                       'token': 'SYNTHETIC_TK'}}
    exported = b''
    for name, source in (('first', make_zip(payloads, with_secrets=True)), ('migrated', None)):
        service = make_service(tmp_path / name)
        with TestClient(create_app(service, owns_service=True)) as client:
            response = (client.post('/api/backup/import', headers=ZIP_HEADERS, content=source) if source else
                        client.post('/api/backup/import', json={'archive': b64encode(exported).decode(), 'password': password}))
            assert response.status_code == 200 and all(not row['skipped'] for row in response.json()['categories'].values())
            assert service.scheduler.get_rule('rule').next_run_at
            next_archive = client.post('/api/backup/export', json={'include_secrets': True, 'password': password}).content
            if source:
                exported = next_archive
            else:
                assert zip_content(decrypt(exported, password))[1] == zip_content(decrypt(next_archive, password))[1]
                assert service.pool.get('a').status_snapshot()['state'] == 'idle'
                assert not service.get_queue('a') and service.notifications.config_snapshot().enabled
                assert Path(service.get_config(device_id='a')['path']).is_relative_to(tmp_path / 'migrated')
