from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from yys.roster_audit import audit_roster, collect_references
from yys.settings import Settings


def test_resolves_duplicate_names_and_numbered_slots_and_audits_plans_and_schedules():
    now = datetime.now(timezone.utc)
    stamp = (now - timedelta(days=15)).isoformat()
    settings = Settings()
    settings = replace(settings, solo=replace(settings.solo, preset_enabled=True, preset='日常/主队'))
    plan = {'id': 'p', 'name': '刷材料', 'items': [{'task': 'solo', 'options': {'team_preset': '1-2'}}]}
    schedules = [{'id': 'r', 'device_id': 'dev', 'account_id': 'alice', 'target_type': 'preset', 'target_key': 'p'},
                 {'id': 'other', 'device_id': 'dev', 'account_id': 'bob', 'target_type': 'task', 'target_key': 'solo'}]
    refs = collect_references(settings, [plan], schedules, device_id='dev', account_id='alice')
    entries = [{'name': '主队', 'position': 1, 'integrity': {}}, {'name': '主队', 'position': 2,
                'integrity': {'missing_souls': True, 'empty_slots': [4], 'duplicate_slots': [[1, 3]]}}]
    report = audit_roster({'complete': True, 'updated_at': now.isoformat(), 'groups': [
        {'name': '【日常】', 'position': 1, 'entries': entries, 'updated_at': stamp}]}, refs, now=now)
    rows = report['rows']
    assert [row['origin'] for row in rows] == ['config', 'plan', 'schedule']
    assert [i['code'] for i in rows[0]['issues']] == ['ambiguous_team', 'stale']
    assert all([i['code'] for i in row['issues']] == ['missing_souls', 'empty_slots', 'duplicate_slots', 'stale']
               for row in rows[1:])
    assert report['errors'] == 3


def test_full_and_partial_catalogs_distinguish_absence_unknown_and_legacy():
    stamp = datetime.now(timezone.utc).isoformat()
    ref = {'task': 'solo', 'reference': '日常/主队', 'source': '设备配置', 'origin': 'config'}
    def issues(catalog):
        return [issue['code'] for issue in audit_roster(catalog, [ref])['rows'][0]['issues']]
    assert issues({}) == ['unsynced']
    assert issues({'updated_at': stamp, 'complete': False, 'groups': []}) == ['unread_group']
    assert issues({'updated_at': stamp, 'complete': True, 'groups': []}) == ['missing_group']
    assert issues({'updated_at': stamp, 'groups': [{'name': '日常', 'teams': []}]}) == ['missing_team']
    assert issues({'updated_at': stamp, 'groups': [{'name': '日常', 'teams': ['主队']}]}) == ['unread_integrity']
    assert issues({'updated_at': stamp, 'groups': [{'name': '日常', 'teams': []}, {'name': '【日常】', 'teams': []}]}) == ['ambiguous_group']
    assert issues({'ambiguous_groups': {'日常': stamp}}) == ['ambiguous_group']
    ref['reference'] = '1-3'
    assert issues({'updated_at': stamp, 'groups': [{'name': '日常', 'teams': ['主队']}]}) == ['unread_integrity']


def test_preflight_and_doctor_report_the_bound_account_and_exact_soul_warning(tmp_path, capsys):
    import json
    from yys.doctor import doctor
    from yys.persistence import Journal, device_state_root, journal_scope
    from yys.roster_audit import preflight_warnings
    from yys.settings import load

    cfg = tmp_path / 'one.toml'
    cfg.write_text('[solo]\npreset_enabled = true\npreset = "日常/主队"\n[secret]\npreset_enabled = true\npreset = "日常/已移除"', encoding='utf-8')
    console = tmp_path / '.maaplus/console'
    console.mkdir(parents=True)
    (console / 'devices.json').write_text(json.dumps({'devices': [{'id': 'device', 'identity': 'physical', 'accounts': {
        'main': {'config_file': 'one.toml'}, 'alt': {'config_file': 'other.toml'}}}]}), encoding='utf-8')
    root = device_state_root(tmp_path, 'physical', 'main')
    Journal('roster_catalog', root).write({'updated_at': datetime.now(timezone.utc).isoformat(), 'complete': True,
          'groups': [{'name': '日常', 'entries': [{'name': '主队', 'position': 1, 'integrity': {'missing_souls': True}}]}]})
    with journal_scope(root):
        assert preflight_warnings(load(cfg), 'solo') == ('日常/主队 · 游戏预设显示「御魂不全」',)
    assert doctor(config=cfg) == 1
    report = capsys.readouterr().out
    assert '[失败] 队伍预设' in report and '御魂不全' in report and '已同步分组中没有这支队伍' in report


def test_roster_report_http_reads_only_the_requested_account(tmp_path):
    from fastapi.testclient import TestClient
    from yys.console.api import create_app
    from yys.console.service import ConsoleService
    from yys.persistence import Journal, device_state_root

    profiles = {}
    for key in ('a', 'b'):
        (tmp_path / f'{key}.toml').write_text('[solo]\npreset_enabled=true\npreset="日常/主队"', encoding='utf8')
        profiles[key] = {'role': key, 'server': '一区', 'channel': '官服', 'login_id': key, 'config_file': f'{key}.toml'}
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None, toolkit_finder=lambda: [])
    with TestClient(create_app(service, owns_service=True)) as client:
        service.add_device({'id': 'offline', 'serial': 'offline', 'accounts': profiles, 'confirm_account_switch': True})
        identity = service._ensure_device('offline').identity
        for account in profiles:
            Journal('roster_catalog', device_state_root(tmp_path, identity, account)).write({
                'updated_at': datetime.now(timezone.utc).isoformat(), 'complete': True, 'groups': [
                    {'name': '日常', 'entries': [{'position': 1, 'name': '主队', 'integrity': {'missing_souls': account == 'a'}}]}]})
        url = '/api/devices/offline/roster-audit'
        assert client.get(url).status_code == 400
        assert client.get(url + '?account_id=missing').status_code == 400
        for account in profiles:
            response = client.get(url, params={'account_id': account})
            assert response.status_code == 200
            report = response.json()
            assert report['device_id'] == 'offline' and report['account_id'] == account
            assert report['errors'] == (1 if account == 'a' else 0)


@pytest.mark.native
def test_reviewed_roster_has_five_portraits_and_four_real_empty_slots():
    import numpy as np
    from PIL import Image
    from maaplus import Tick
    from yys.diagnostics import image_runtime
    from yys.handlers.roster_catalog import team_page

    path = Path('tests/fixtures/live/preset/capture-f0429bf664e16076.png')
    with Image.open(path) as src:
        pixels = np.asarray(src.convert('RGB'))[:, :, ::-1].copy()
    with image_runtime(compact=True) as runtime:
        runtime.observe_frame(pixels, 'roster')
        one, two = team_page(Tick(runtime, pixels)).rows
        assert one.name == '【椒图】1' and one.integrity == {'empty_slots': [], 'duplicate_slots': [], 'missing_souls': False}
        assert two.name == '【椒图】2' and two.integrity == {'empty_slots': [2, 3, 4, 5], 'duplicate_slots': [], 'missing_souls': False}
