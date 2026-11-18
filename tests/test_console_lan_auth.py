"""Tests for opt-in LAN access, pairing flow, session enforcement, and admin guards."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from starlette.websockets import WebSocketDisconnect

from yys import cli
from yys.console import server as console_server
from yys.console.api import create_app
from yys.console.auth import LanAuthManager, SESSION_COOKIE_NAME, resolve_bind_host
from yys.console.service import ConsoleService


def _fake_adb_runner(command, **kwargs):
    cmd = list(command)
    if len(cmd) >= 2 and cmd[1] == 'devices':
        return SimpleNamespace(returncode=0, stdout='List of devices attached\n127.0.0.1:16384 device\n')
    return SimpleNamespace(returncode=0, stdout='MUMU_LAN_TEST\n')


def _make_service(tmp_path: Path) -> ConsoleService:
    (tmp_path / 'config.example.toml').write_text('[device]\nserial = "127.0.0.1:16384"\n', encoding='utf-8')
    return ConsoleService(
        tmp_path,
        start_scheduler=False,
        discovery_runner=_fake_adb_runner,
    )


def _pair_cookie_header(resp) -> dict[str, str]:
    set_cookie = resp.headers.get('set-cookie', '')
    assert f'{SESSION_COOKIE_NAME}=' in set_cookie
    assert 'HttpOnly' in set_cookie
    assert 'SameSite=strict' in set_cookie or 'samesite=strict' in set_cookie.lower()
    assert 'Path=/' in set_cookie
    # LAN runs over plain HTTP; Secure attribute must NOT be present.
    assert 'Secure' not in set_cookie.replace('SameSite=strict', '')
    token_part = set_cookie.split(f'{SESSION_COOKIE_NAME}=', 1)[1].split(';', 1)[0]
    return {'Cookie': f'{SESSION_COOKIE_NAME}={token_part}'}


def test_default_mode_preserves_local_security_boundaries(tmp_path: Path) -> None:
    dist_dir = tmp_path / 'dist'
    dist_dir.mkdir()
    (dist_dir / 'index.html').write_text('<!doctype html><div id="root">ok</div>', encoding='utf-8')

    service = _make_service(tmp_path)
    app = create_app(service, dist_dir=dist_dir)
    try:
        with TestClient(app) as local_client:
            status = local_client.get('/api/auth/status')
            assert status.status_code == 200
            assert status.json() == {'lan': False, 'remote': False, 'paired': True, 'can_admin': True}
            assert local_client.get('/api/snapshot').status_code == 200
            # LAN private host & origin remain rejected when --lan is disabled.
            assert local_client.get('/api/snapshot', headers={'Host': '192.168.1.10:8765'}).status_code == 400
            assert (
                local_client.get('/api/snapshot', headers={'Origin': 'http://192.168.1.10:8765'}).status_code == 403
            )
            assert local_client.post('/api/auth/pair', json={'token': 'anything'}).status_code == 403

        with TestClient(app, client=('192.168.1.50', 54321)) as remote_client:
            assert remote_client.get('/').status_code == 200
            assert remote_client.get('/api/snapshot').status_code == 401
    finally:
        service.close()


def test_lan_cli_and_bind_host_validation(tmp_path: Path, monkeypatch, capsys) -> None:
    assert resolve_bind_host(None, lan=False) == '127.0.0.1'
    assert resolve_bind_host(None, lan=True) == '0.0.0.0'
    assert resolve_bind_host('0.0.0.0', lan=True) == '0.0.0.0'
    assert resolve_bind_host('192.168.1.25', lan=True) == '192.168.1.25'
    assert resolve_bind_host('10.0.0.8', lan=True) == '10.0.0.8'
    assert resolve_bind_host('172.16.5.2', lan=True) == '172.16.5.2'
    assert resolve_bind_host('127.0.0.1', lan=True) == '127.0.0.1'
    assert resolve_bind_host('::1', lan=True) == '::1'

    for bad_host in ('8.8.8.8', '1.1.1.1', '100.64.0.1', '169.254.1.1', 'example.com'):
        with pytest.raises(ValueError):
            resolve_bind_host(bad_host, lan=True)

    with pytest.raises(SystemExit) as exc_info:
        cli.main(['console', '--lan', '--host', '8.8.8.8', '--config-dir', str(tmp_path)])
    assert exc_info.value.code == 1
    assert '公网' in capsys.readouterr().err

    captured_calls: list[dict] = []

    def fake_uvicorn_run(app, **kwargs):
        captured_calls.append({'app': app, **kwargs})

    monkeypatch.setattr(console_server, '_require_console_deps', lambda: SimpleNamespace(run=fake_uvicorn_run))
    monkeypatch.setattr(console_server, 'discover_private_ipv4_addresses', lambda *, bind_host=None: ['192.168.1.42'])

    rc = cli.main(['console', '--lan', '--port', '9876', '--config-dir', str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert 'http://192.168.1.42:9876/?pair=' in out
    assert '安全警告' in out
    assert '未加密' in out
    assert len(captured_calls) == 1
    assert captured_calls[0]['host'] == '0.0.0.0'
    assert captured_calls[0]['port'] == 9876
    assert captured_calls[0]['access_log'] is False
    # Cleanly close lifespan/service created inside serve()
    captured_calls[0]['app'].state.console_service.close()


def test_lan_host_origin_and_forged_proxy_headers(tmp_path: Path) -> None:
    dist_dir = tmp_path / 'dist'
    dist_dir.mkdir()
    (dist_dir / 'index.html').write_text('<!doctype html><div id="root">ok</div>', encoding='utf-8')

    service = _make_service(tmp_path)
    auth = LanAuthManager(lan=True)
    app = create_app(
        service,
        dist_dir=dist_dir,
        lan=True,
        lan_ips=['192.168.1.10'],
        port=8765,
        auth_manager=auth,
    )
    try:
        with TestClient(app, base_url='http://192.168.1.10:8765', client=('192.168.1.50', 50000)) as phone:
            # Spoofed proxy headers must NEVER elevate remote client to loopback or admin.
            spoof_headers = {
                'X-Forwarded-For': '127.0.0.1',
                'X-Real-IP': '127.0.0.1',
                'Forwarded': 'for=127.0.0.1',
            }
            st = phone.get('/api/auth/status', headers=spoof_headers)
            assert st.status_code == 200
            assert st.json() == {'lan': True, 'remote': True, 'paired': False, 'can_admin': False}
            assert phone.get('/api/snapshot', headers=spoof_headers).status_code == 401

            # Foreign hosts and foreign/mismatched origins must be rejected.
            assert phone.get('/', headers={'Host': 'evil.example:8765'}).status_code == 400
            assert (
                phone.get(
                    '/api/auth/status',
                    headers={'Host': '192.168.1.10:8765', 'Origin': 'https://evil.example'},
                ).status_code
                == 403
            )
            assert (
                phone.get(
                    '/api/auth/status',
                    headers={'Host': '192.168.1.10:8765', 'Origin': 'http://192.168.1.10:9999'},
                ).status_code
                == 403
            )
            assert (
                phone.get(
                    '/api/auth/status',
                    headers={'Host': '192.168.1.10:8765', 'Origin': 'http://192.168.1.99:8765'},
                ).status_code
                == 403
            )
            # Same-origin matching Host passes Origin check.
            assert (
                phone.get(
                    '/api/auth/status',
                    headers={'Host': '192.168.1.10:8765', 'Origin': 'http://192.168.1.10:8765'},
                ).status_code
                == 200
            )
            # WebSocket without session or with foreign origin closes cleanly (1008).
            with pytest.raises(WebSocketDisconnect) as ws_err:
                with phone.websocket_connect('/api/ws'):
                    pytest.fail('unpaired WS should not connect')
            assert ws_err.value.code == 1008
            with pytest.raises(WebSocketDisconnect) as ws_err2:
                with phone.websocket_connect('/api/ws', headers={'Origin': 'https://evil.example'}):
                    pytest.fail('foreign origin WS should not connect')
            assert ws_err2.value.code == 1008
    finally:
        service.close()


def test_pairing_rate_limit_permissions_revoke_and_no_secret_logs(tmp_path: Path) -> None:
    dist_dir = tmp_path / 'dist'
    dist_dir.mkdir()
    (dist_dir / 'index.html').write_text('<!doctype html><div id="root">ok</div>', encoding='utf-8')

    now = [1000.0]
    service = _make_service(tmp_path)
    device = service.add_device({'name': '模拟器1', 'serial': '127.0.0.1:16384', 'safe_mode': True})
    dev_id = device['id']
    auth = LanAuthManager(lan=True, clock=lambda: now[0])
    app = create_app(
        service,
        dist_dir=dist_dir,
        lan=True,
        lan_ips=['192.168.1.10'],
        port=8765,
        auth_manager=auth,
    )
    initial_token = auth.pairing_token

    try:
        # Attacker IP hits rate limit after 10 failures.
        with TestClient(app, base_url='http://192.168.1.10:8765', client=('192.168.1.66', 50000)) as attacker:
            for _ in range(10):
                bad = attacker.post('/api/auth/pair', json={'token': 'wrong-token'})
                assert bad.status_code == 401
            throttled = attacker.post('/api/auth/pair', json={'token': initial_token})
            assert throttled.status_code == 429

        # Legitimate phone IP can still pair normally.
        with TestClient(app, base_url='http://192.168.1.10:8765', client=('192.168.1.50', 50000)) as phone:
            pair_resp = phone.post(
                '/api/auth/pair',
                json={'token': initial_token},
                headers={'Origin': 'http://192.168.1.10:8765'},
            )
            assert pair_resp.status_code == 200
            cookie_headers = _pair_cookie_header(pair_resp)
            status = phone.get('/api/auth/status')
            assert status.json() == {'lan': True, 'remote': True, 'paired': True, 'can_admin': False}

            # Paired operator can view & operate queues/schedules/logs/history and WS.
            assert phone.get('/api/snapshot').status_code == 200
            assert phone.get('/api/config').status_code == 200
            q_resp = phone.post(f'/api/devices/{dev_id}/queue', json={'task': 'awakening', 'times': 2})
            assert q_resp.status_code == 200
            sched_resp = phone.post(
                '/api/schedules',
                json={
                    'name': '每日觉醒',
                    'device_id': dev_id,
                    'kind': 'daily',
                    'time_hhmm': '09:00',
                    'target_type': 'task',
                    'target_key': 'awakening',
                    'times': 1,
                },
            )
            assert sched_resp.status_code == 200
            rule = sched_resp.json()
            toggle = f"/api/schedules/{rule['id']}/enabled"
            assert phone.patch(toggle, json={'enabled': 'false'}).status_code == 400
            paused = phone.patch(toggle, json={'enabled': False})
            assert paused.status_code == 200
            assert paused.json() == {**rule, 'enabled': False, 'next_run_at': ''}
            with phone.websocket_connect(
                'ws://192.168.1.10:8765/api/ws',
                headers={**cookie_headers, 'Origin': 'http://192.168.1.10:8765'},
            ) as ws:
                first_msg = ws.receive_json()
                assert first_msg['type'] == 'snapshot'

            # Admin routes MUST return 403 with actionable Chinese message even when paired.
            admin_attempts = [
                phone.post('/api/devices/discover', json={}),
                phone.post('/api/devices', json={'name': 'x', 'serial': '127.0.0.1:16416'}),
                phone.patch(f'/api/devices/{dev_id}', json={'safe_mode': False}),
                phone.delete(f'/api/devices/{dev_id}'),
                phone.post('/api/config', json={'config_file': 'config.toml', 'raw_toml': '[device]\nserial="x"\n'}),
                phone.post('/api/config/from-example', json={'config_file': 'config2.toml'}),
                phone.put('/api/ui-config', json=phone.get('/api/ui-config').json()),
                phone.get('/api/auth/lan-info'),
                phone.post('/api/auth/revoke-all'),
            ]
            for resp in admin_attempts:
                assert resp.status_code == 403
                assert '请在电脑上操作' in resp.json()['detail']

        # Loopback desktop sees session count and can call admin & revoke-all.
        with TestClient(app, base_url='http://127.0.0.1:8765', client=('127.0.0.1', 40000)) as desktop:
            lan_info = desktop.get('/api/auth/lan-info')
            assert lan_info.status_code == 200
            info_data = lan_info.json()
            assert info_data['lan'] is True
            assert info_data['session_count'] == 1
            assert info_data['urls'] == [f'http://192.168.1.10:8765/?pair={initial_token}']

            revoked = desktop.post('/api/auth/revoke-all')
            assert revoked.status_code == 200
            revoked_data = revoked.json()
            assert revoked_data['session_count'] == 0
            new_token = auth.pairing_token
            assert new_token != initial_token
            assert revoked_data['urls'] == [f'http://192.168.1.10:8765/?pair={new_token}']

        # Previous phone cookie is now rejected; old token cannot re-pair; new token works.
        with TestClient(app, base_url='http://192.168.1.10:8765', client=('192.168.1.50', 50000)) as phone2:
            assert phone2.get('/api/snapshot', headers=cookie_headers).status_code == 401
            assert phone2.post('/api/auth/pair', json={'token': initial_token}).status_code == 401
            re_pair = phone2.post('/api/auth/pair', json={'token': new_token})
            assert re_pair.status_code == 200

            # Idle session expires after 7 days.
            now[0] += 7 * 24 * 3600 + 5
            assert phone2.get('/api/snapshot').status_code == 401

        # Token must never appear in logs or workspace files.
        logs = service.log_store.query(dev_id, limit=1000)
        assert initial_token not in str(logs)
        assert new_token not in str(logs)
        for p in tmp_path.rglob('*'):
            if p.is_file():
                content = p.read_text(encoding='utf-8', errors='ignore')
                assert initial_token not in content
                assert new_token not in content
    finally:
        service.close()
