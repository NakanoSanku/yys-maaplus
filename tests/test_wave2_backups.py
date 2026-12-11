"""Multi-account round trips and local credentials without network or real accounts."""
from base64 import b64encode
import json

import pytest

from yys import vault
from yys.console.backup import read_archive
from yys.console.service import ConsoleService
from yys.notifications import PushNotifications


@pytest.mark.parametrize('mode', ['merge', 'replace'])
def test_device_accounts_plan_policy_and_toml_have_lossless_restore(tmp_path, mode):
    source = tmp_path / 'source'
    source.mkdir()
    base = b'[mail]\r\n# device config\r\n'
    alt = b'\xef\xbb\xbf[mail]\r\n# alternate config\r\n'
    (source / 'config.toml').write_bytes(base)
    (source / 'alternate.toml').write_bytes(alt)
    account = {'name': 'alternate', 'channel': 'test', 'login_id': 'fake-account',
               'server': 'test-server', 'role': 'test-role', 'config_file': 'alternate.toml'}
    first = ConsoleService(source, start_scheduler=False)
    try:
        first.add_device({'id': 'test', 'serial': 'offline', 'accounts': {'alt': account},
                          'confirm_account_switch': True})
        plan = first.save_preset('budget', [{'task': 'solo', 'times': 2, 'account_id': 'alt',
                                             'only_if': 'tickets_full', 'stamina_cost': 6}],
                                 max_stamina_budget=12)
        first.upsert_schedule({'name': 'scheduled', 'device_id': 'test', 'target_type': 'preset',
                               'target_key': plan['id'], 'account_id': 'alt', 'auto_start': False})
        archive, _ = first.export_backup()
    finally:
        first.close()
    second = ConsoleService(tmp_path / 'restored', start_scheduler=False)
    try:
        preview = second.import_backup(archive, dry_run=True, mode=mode)
        assert all(not row['skipped'] for row in preview['categories'].values())
        second.import_backup(archive, mode=mode)
        restored, = second.list_devices()
        assert restored['accounts']['alt']['role'] == account['role']
        assert (second.workspace_dir / restored['config_file']).read_bytes() == base
        assert (second.workspace_dir / restored['accounts']['alt']['config_file']).read_bytes() == alt
        assert next(item for item in second.list_presets() if item['id'] == plan['id']) == plan
        assert second.list_schedules()['rules'][0]['account_id'] == 'alt'
    finally:
        second.close()


def test_secret_backup_requires_passphrase_and_rejects_wrong_password(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False)
    try:
        service.notifications.save({'provider': 'pushplus', 'token': 'synthetic-portable-secret'})
        with pytest.raises(ValueError, match='口令'):
            service.export_backup(include_secrets=True)
        password = 'offline backup password'
        content, name = service.export_backup(include_secrets=True, password=password)
        assert name.endswith('.yysbak') and b'synthetic-portable-secret' not in content
        with pytest.raises(ValueError, match='口令不正确'):
            read_archive(content, password='different password')
        cfg = json.loads(read_archive(content, password=password).files['notifications.json'])
        assert cfg['token'] == 'synthetic-portable-secret'
    finally:
        service.close()


@pytest.mark.skipif(not vault.available(), reason='Windows current-user DPAPI')
def test_dpapi_migrates_old_plaintext_and_preserves_only_ciphertext_on_disk(tmp_path):
    push = PushNotifications(tmp_path)
    try:
        push.path.parent.mkdir()
        push.path.write_text(json.dumps({'provider': 'pushplus', 'token': 'synthetic-legacy-secret'}))
        assert push.config_snapshot().token == 'synthetic-legacy-secret'
        assert set(json.loads(push.path.read_bytes())) == {'vault', 'protected'}
        assert b'synthetic-legacy-secret' not in push.path.read_bytes()
        push.save({'on_success': False})
        assert push.config_snapshot().token == 'synthetic-legacy-secret'
        assert b64encode(b'synthetic-legacy-secret') not in push.path.read_bytes()
    finally:
        push.close()
