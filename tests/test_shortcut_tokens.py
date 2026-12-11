from datetime import datetime, timedelta, timezone
import json

from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.console.shortcuts import ShortcutTokens


def test_scoped_bearer_grants_one_preset_and_can_be_revoked(tmp_path, monkeypatch):
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **k: None)
    service.add_device({'id': 'demo', 'serial': 'offline-shortcut'})
    service.save_preset('每日', [{'task': 'mail', 'times': 1}], preset_id='daily')
    service.save_preset('其他', [{'task': 'agency', 'times': 1}], preset_id='other')
    started = []
    monkeypatch.setattr(service, 'start_device', lambda device: started.append(device) or {'state': 'running'})
    app = create_app(service, lan=True, lan_ips=['192.168.1.10'])
    try:
        with TestClient(app) as local, TestClient(app, client=('192.168.1.11', 54321)) as mobile:
            path = '/api/auth/shortcuts'
            response = local.post(path, json={'scope': 'trigger_preset:daily', 'hours': 12, 'device_id': 'demo'})
            assert response.is_success, response.text
            assert response.headers['cache-control'] == 'no-store'
            grant = response.json()
            auth = {'Authorization': 'Bearer ' + grant['token']}
            assert grant['token'] not in ShortcutTokens(tmp_path).path.read_text('utf-8')
            assert 'token' not in local.get(path).json()['items'][0]
            assert mobile.post('/api/quick/presets/daily').status_code == 401
            assert mobile.post('/api/quick/presets/other', headers=auth).status_code == 403
            assert mobile.post('/api/quick/pause', headers=auth).status_code == 403
            assert mobile.get('/api/quick/status', headers=auth).status_code == 403
            assert mobile.get('/api/config', headers=auth).status_code == 403
            assert local.post('/api/config', headers=auth, json={}).status_code == 403
            assert mobile.post('/api/quick/presets/daily', headers=auth).json() == {'added': 1, 'started': True}
            assert started == ['demo'] and service.get_queue('demo')[0]['task'] == 'mail'
            audit_prefix = 'shortcut:' + grant['id']
            assert service.audit.page(source=audit_prefix)['items'][0]['action'] == 'shortcut.run'
            assert local.delete(path + '/' + grant['id']).json() == {'revoked': True}
            assert mobile.post('/api/quick/presets/daily', headers=auth).status_code == 403
    finally:
        service.close()


def test_expiry_persists_through_restart_and_hash_never_appears_in_api(tmp_path):
    now = datetime(2026, 12, 9, 14, tzinfo=timezone.utc)
    store = ShortcutTokens(tmp_path, clock=lambda: now)
    read = store.issue('read_status', 1)
    persisted = ShortcutTokens(tmp_path, clock=lambda: now)
    assert persisted.authorize(read['token'], 'read_status')['id'] == read['id']
    assert read['token'] not in json.dumps(persisted.list())
    now += timedelta(hours=1)
    assert persisted.authorize(read['token'], 'read_status') is None
