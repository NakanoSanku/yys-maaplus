import json
from pathlib import Path

import pytest

from yys.cli import main
from yys.config_migrations import migrate_config_dict, migrate_file, patch_document
from yys.console.config_store import read_config_view, render_form_patch
from yys.persistence import Journal
from yys.settings import parse_toml


def test_form_patch_roundtrips_the_complete_example(tmp_path):
    raw = Path('config.example.toml').read_bytes()
    path = tmp_path / 'config.toml'
    path.write_bytes(raw)
    assert render_form_patch(path, {}).encode() == raw
    changed = render_form_patch(path, {'device': {'interval_ms': 190}})
    assert changed.encode() == raw.replace(b'interval_ms = 300', b'interval_ms = 190', 1)
    assert patch_document('enabled = true  # keep\r\n', {'enabled': True}) == 'enabled = true  # keep\r\n'


def test_migration_is_pure_idempotent_and_dry_run_is_read_only(tmp_path):
    original = {'agency': {'mode': 'old'}, 'golden': {}, 'solo': {'times': 3}}
    data, report = migrate_config_dict(original)
    assert original['agency'] == {'mode': 'old'}
    assert data == {'schema_version': 1, 'agency': {}, 'solo': {'times': 3}}
    assert report.removed == ('agency.mode', 'golden')
    assert migrate_config_dict(data)[0] == data
    path = tmp_path / 'config.toml'
    text = '# 我的配置\n[agency]\nmode="old"\n[solo]\ntimes = 3 # 保留\n'
    path.write_text(text, encoding='utf-8', newline='\n')
    assert read_config_view(path)['migration']['removed'] == ('agency.mode',)
    assert main(['config', 'migrate', '--dry-run', '--config', str(path)]) == 0
    assert path.read_bytes() == text.encode() and not path.with_suffix('.toml.bak').exists()
    migrate_file(path, dry_run=False)
    migrated = path.read_text(encoding='utf-8')
    assert parse_toml(migrated, source=path).solo.times == 3
    assert 'schema_version = 1' in migrated and 'mode=' not in migrated
    assert 'times = 3 # 保留' in migrated and '# 我的配置' in migrated
    assert path.with_suffix('.toml.bak').read_bytes() == text.encode()


@pytest.mark.parametrize('version', [True, -1, 2, '1'])
def test_unknown_config_and_journal_versions_refuse_to_overwrite(tmp_path, version):
    with pytest.raises(ValueError, match='schema_version'):
        migrate_config_dict({'schema_version': version})
    journal = Journal('purchases', tmp_path)
    journal.path.write_text(json.dumps({'schema_version': version}), encoding='utf-8')
    with pytest.raises(ValueError, match='schema_version'):
        journal.write({'purchased': 0})
    assert json.loads(journal.path.read_text()) == {'schema_version': version}


def test_flat_legacy_journal_upgrades_on_next_write(tmp_path):
    journal = Journal('weekly_shop', tmp_path)
    journal.path.write_text('{"pending":2}', encoding='utf-8')
    assert journal.read() == {'pending': 2}
    journal.write(journal.read())
    assert json.loads(journal.path.read_text()) == {'schema_version': 1, 'pending': 2}
    assert journal.read() == {'pending': 2}


@pytest.mark.parametrize('name', ['starter', 'hoarder', 'duelist', 'guild_grinder', 'safe_probe'])
def test_every_profile_preserves_device_and_ships_a_valid_queue(tmp_path, name):
    from yys.profiles import apply_profile
    from yys.diagnostics import validate_live_settings
    from yys.tasks import find_task, validate_task_run
    path = tmp_path / 'local.toml'
    device = '[device]\nserial = "emulator-5566" # 第二台\nadb_path = "emulator/adb.exe"\n'
    path.write_bytes(device.encode())
    preview = apply_profile(path, name, dry_run=True)
    assert not preview['saved'] and not preview['warnings'] and preview['diff']
    assert path.read_bytes() == device.encode()
    saved = apply_profile(path, name, dry_run=False)
    assert saved['saved'] and path.with_name('local.toml.bak').read_bytes() == device.encode()
    assert device in path.read_text(encoding='utf-8')
    settings = parse_toml(path.read_text(encoding='utf-8'), source=path)
    for item in saved['plan']['items']:
        validate_task_run(settings, item['task'], item['times'])
    assert saved['schedule']['target_key'] == saved['plan']['id'] and not saved['schedule']['enabled']
    validate_live_settings(settings, find_task('mail'), 1)
    from dataclasses import replace
    forbidden = replace(settings, device=replace(settings.device, live_check_serials=('different',)))
    with pytest.raises(ValueError, match='live_check_serials'):
        validate_live_settings(forbidden, find_task('mail'), 1)
