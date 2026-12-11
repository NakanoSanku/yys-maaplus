"""Route inventory and adversarial LAN regressions; all services/devices are offline."""
from pathlib import Path
import re
from types import SimpleNamespace

from fastapi.routing import APIRoute, APIWebSocketRoute
from fastapi.testclient import TestClient
import pytest
from starlette.websockets import WebSocketDisconnect

from yys.console import auth as auth_module, server
from yys.console.api import create_app, OPERATOR_WRITES, require_admin
from yys.console.auth import LanAuthManager, SESSION_COOKIE_NAME, is_allowed_origin
from yys.console.cluster import PEER_PATH, VERSION
from yys.console.shortcuts import SCOPED_ROUTES
from tests.test_console_lan_auth import _make_service


ADMIN = {
    ('GET', '/api/bots'), ('PUT', '/api/bots/{provider}'),
    ('GET', '/api/packs'), ('POST', '/api/packs/preview'), ('POST', '/api/packs/install'),
    ('POST', '/api/packs/{pack_id}/rollback'), ('GET', '/api/packs/{pack_id}/assets/{asset}'),
    ('GET', '/api/auth/shortcuts'), ('POST', '/api/auth/shortcuts'), ('DELETE', '/api/auth/shortcuts/{token_id}'),
    ('POST', '/api/mcp/tool'),
    ('GET', '/api/audit'),
    ('POST', '/api/devices/{device_id}/guided-smoke'), ('POST', '/api/devices/{device_id}/recordings'),
    ('POST', '/api/devices/{device_id}/recordings/{session_id}/steps'),
    ('PUT', '/api/devices/{device_id}/recordings/{session_id}/steps/{index}'),
    ('GET', '/api/devices/{device_id}/recordings/{session_id}/steps/{index}/{phase}'),
    ('POST', '/api/devices/{device_id}/recordings/{session_id}/export'),
    ('GET', '/api/devices/{device_id}/recordings/{session_id}/exports/{name}'),
    ('DELETE', '/api/devices/{device_id}/recordings/{session_id}'),
    ('GET', '/api/studio/tour-batches'), ('GET', '/api/studio/tour-batches/{kind}/{name}/{filename}'),
    ('POST', '/api/studio/tour-promotion'), ('POST', '/api/devices/{device_id}/capture-tour'),
    ('PUT', '/api/stats/daily-goals'),
    ('GET', '/api/version'),
    ('POST', '/api/emulators/windows'), ('GET', '/api/emulators/power'), ('PUT', '/api/emulators/power'),
    ('GET', '/api/emulators/power/standby'), ('DELETE', '/api/emulators/power/standby/{device_id}'),
    ('GET', '/api/devices/{device_id}/journals/pending'), ('POST', '/api/devices/{device_id}/journals/pending'),
    ('GET', '/api/devices/{device_id}/skin-profile'), ('PUT', '/api/devices/{device_id}/skin-profile'),
    ('DELETE', '/api/devices/{device_id}/skin-profile'), ('POST', '/api/devices/{device_id}/skin-profile/test-frame'),
    ('POST', '/api/emulators/{vendor}/{index}/stop'), ('POST', '/api/emulators/{vendor}/{index}/restart'),
    ('POST', '/api/emulators/{vendor}/{index}/repair-display'),
    ('POST', '/api/emulators/{vendor}/{index}/hide'), ('GET', '/api/devices/{device_id}/diagnostics'),
    ('POST', '/api/devices/{device_id}/repair-display'), ('POST', '/api/devices/{device_id}/repair-adb'),
    ('GET', '/api/accounts/matrix'),
    ('POST', '/api/config/migrate'), ('POST', '/api/config/profiles'),
    ('GET', '/api/plugins/events'), ('DELETE', '/api/plugins/events/{event_id}'),
    ('POST', '/api/plugins/events/{event_id}/test-frame'),
    ('POST', '/api/backup/export'), ('GET', '/api/backup/cloud'), ('PUT', '/api/backup/cloud'),
    ('POST', '/api/backup/cloud/push'), ('POST', '/api/backup/cloud/restore'),
    ('GET', '/api/plugins/events/{event_id}'), ('PUT', '/api/plugins/events/{event_id}'),
    ('POST', '/api/plugins/events/{event_id}/approve'),
    ('GET', '/api/emulators'), ('POST', '/api/emulators/{vendor}/{index}/launch'),
    ('POST', '/api/squads/launch'),
    ('GET', '/api/cluster'), ('PUT', '/api/cluster'),
    ('GET', '/api/cluster/fleet'), ('POST', '/api/cluster/squads'),
    ('POST', '/api/schedules/guild-week'),
    ('POST', '/api/devices/{device_id}/calibrate-courtyard'),
    ('GET', '/api/auth/lan-info'), ('POST', '/api/auth/revoke-all'),
    ('POST', '/api/devices'), ('POST', '/api/devices/discover'),
    ('PATCH', '/api/devices/{device_id}'), ('DELETE', '/api/devices/{device_id}'),
    ('POST', '/api/config/apply-profile'), ('POST', '/api/config'), ('POST', '/api/config/from-example'), ('PUT', '/api/ui-config'),
    ('PUT', '/api/maintenance'), ('POST', '/api/maintenance/run'),
    ('GET', '/api/notifications'), ('PUT', '/api/notifications'), ('POST', '/api/notifications/test'),
    ('GET', '/api/backup/export'), ('POST', '/api/backup/import'), ('GET', '/api/config/backup'),
}
READS = {
    '/api/runs/{run_id}/replay-frames', '/api/runs/{run_id}/replay-frame/{index}', '/api/runs/{run_id}/profile',
    '/api/auth/status', '/api/health', '/api/snapshot', '/api/tasks', '/api/devices',
    '/api/stats/anomalies', '/api/history/stats', '/api/config/profiles', '/api/stats/daily-digest',
    '/api/stats/daily-goals',
    '/api/stats/roi', '/api/stats/roi/projection',
    '/api/runs/{run_id}/replay-bundle', '/api/history', '/api/devices/{device_id}/queue', '/api/devices/{device_id}/history', '/api/presets', '/api/devices/{device_id}/screenshot',
    '/api/devices/{device_id}/screenshot/gift',
    '/api/devices/{device_id}/roster-presets', '/api/devices/{device_id}/roster-audit', '/api/devices/{device_id}/task-defaults',
    '/api/devices/{device_id}/logs', '/api/devices/{device_id}/logs/download', '/api/feedback/{filename}',
    '/api/devices/{device_id}/logs/failure-image', '/api/devices/{device_id}/logs/failure-images',
    '/api/schedules', '/api/config', '/api/ui-config', '/api/maintenance',
}
PEER_ROUTES = {('POST', PEER_PATH)}


@pytest.fixture
def console(tmp_path):
    service = _make_service(tmp_path)
    auth = LanAuthManager(lan=True)
    app = create_app(service, lan=True, lan_ips=['192.168.1.10'], auth_manager=auth)
    yield app, auth, service
    service.close()


def test_every_api_route_requires_auth_and_writes_are_classified(console):
    app, auth, service = console
    # FastAPI may keep included routers nested instead of flattening app.routes.
    def api_routes(routes):
        for route in routes:
            if hasattr(route, 'original_router'):
                yield from api_routes(route.original_router.routes)
            else:
                yield route

    routes = list(api_routes(app.routes))
    with TestClient(app, client=('192.168.1.50', 1234)) as phone:
        inventory = set()
        for route in routes:
            if not route.path.startswith('/api/'):
                continue
            path = re.sub(r'\{[^}]+\}', 'missing', route.path)
            if isinstance(route, APIWebSocketRoute):
                with pytest.raises(WebSocketDisconnect) as exc:
                    with phone.websocket_connect(path):
                        pytest.fail('unpaired WebSocket accepted')
                assert exc.value.code == 1008
                continue
            assert isinstance(route, APIRoute)
            for method in route.methods:
                key = method, route.path
                inventory.add(key)
                assert (key in ADMIN or key in OPERATOR_WRITES or key in SCOPED_ROUTES or key in PEER_ROUTES
                        or (method == 'GET' and route.path in READS)), key
                if route.path in ('/api/auth/pair', '/api/auth/status'):
                    continue
                assert phone.request(method, path, json={}).status_code == 401, key
        assert ADMIN <= inventory
        assert OPERATOR_WRITES <= inventory
        assert SCOPED_ROUTES <= inventory
        assert PEER_ROUTES <= inventory
        assert PEER_ROUTES.isdisjoint(ADMIN | OPERATOR_WRITES | SCOPED_ROUTES)
        assert phone.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
        for route in routes:
            if not isinstance(route, APIRoute):
                continue
            for method in route.methods:
                if (method, route.path) not in ADMIN:
                    continue
                assert any(d.call is require_admin for d in route.dependant.dependencies)
                path = re.sub(r'\{[^}]+\}', 'missing', route.path)
                result = phone.request(method, path, json={})
                assert result.status_code == 403, (method, path)
                assert '请在电脑上操作' in result.json()['detail']
        # No device operation can have occurred during the exhaustive denial checks.
        assert service.list_devices() == []
    with TestClient(app, client=('127.0.0.1', 1234)) as local:
        for method, path_template in ADMIN:
            path = re.sub(r'\{[^}]+\}', 'missing', path_template)
            # Invalid/absent targets may be 400/404, but never authorization failures.
            assert local.request(method, path, json={}).status_code not in (401, 403), (method, path)


def test_cluster_exchange_requires_the_bound_peer_even_for_paired_clients(console):
    app, auth, service = console
    peer_address = '192.168.1.50'
    token = 'offline-cluster-contract-peer-token'
    fleet_request = {'version': VERSION, 'fleet': True}
    with TestClient(app, client=('127.0.0.1', 1234)) as local:
        config = {'node_id': 'local', 'peers': [{'node_id': 'peer', 'host': peer_address, 'port': 8765, 'token': token}]}
        response = local.put('/api/cluster', json=config)
        assert response.status_code == 200 and token not in response.text
        assert local.post(PEER_PATH, json=fleet_request).status_code == 401
    with TestClient(app, client=(peer_address, 1234)) as phone:
        assert phone.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
        denied = phone.post(PEER_PATH, json=fleet_request)
        assert denied.status_code == 401 and denied.headers['WWW-Authenticate'] == 'Bearer'
        headers = {'Authorization': 'Bearer ' + token, 'X-YYS-Node': 'peer'}
        allowed = phone.post(PEER_PATH, json=fleet_request, headers=headers)
        assert allowed.status_code == 200 and allowed.json() == {'version': VERSION, 'devices': []}
        for method, path in (('GET', '/api/cluster'), ('GET', '/api/cluster/fleet'), ('PUT', '/api/cluster'),
                             ('POST', '/api/cluster/squads'), ('POST', '/api/global/start'), ('GET', '/api/audit')):
            assert phone.request(method, path, json={}, headers=headers).status_code == 403, (method, path)
    rows = service.audit.page()['items']
    assert [(row['source'], row['action']) for row in rows] == [('loopback', 'cluster.configure')]


def test_countdown_run_now_claims_displayed_occurrence_once(console, monkeypatch):
    from datetime import datetime, timedelta
    app, _, service = console
    service.add_device({'id': 'd1', 'serial': 'fake'})
    monkeypatch.setattr(service, 'start_device', lambda *_: None)
    rule = service.upsert_schedule({'id': 'renewal-d1-foster', 'name': '寄养续排', 'kind': 'once',
                                    'target_type': 'task', 'target_key': 'foster', 'device_id': 'd1',
                                    'run_at': (datetime.now().astimezone() + timedelta(hours=2)).isoformat()})
    with TestClient(app) as client:
        url = '/api/schedules/renewal-d1-foster/run-now'
        assert client.post(url, json={'next_run_at': '旧的时间'}).status_code == 409
        assert client.post(url, json={'next_run_at': rule['next_run_at']}).status_code == 200
        assert client.post(url, json={'next_run_at': rule['next_run_at']}).status_code == 409
        assert [row['task'] for row in client.get('/api/devices/d1/queue').json()['items']] == ['foster']


def test_paired_phone_moves_only_pending_slots_when_prioritizing(console, monkeypatch):
    app, auth, service = console
    service.add_device({'id': 'd1', 'serial': 'fake'})
    service.enqueue('d1', task='mail')
    finished = service._pop_next_pending('d1')
    finished.status = 'done'
    service._handle_item_finished('d1', finished)
    service.enqueue('d1', task='solo', times=5)
    active = service._pop_next_pending('d1')
    first = service.enqueue('d1', task='spirit', times=2)
    other = service.enqueue('d1', task='mail')
    card = service.enqueue('d1', task='barrier_card', options={'card_types': ['太鼓', '斗鱼']})
    original = service.reorder_queue('d1', [first['id'], finished.id, other['id'], card['id']])
    expected = [original[index] for index in (0, 4, 2, 1, 3)]
    path = '/api/devices/d1/queue'

    def fail_save():
        raise OSError('queues locked')

    with TestClient(app, client=('192.168.1.50', 1234)) as phone:
        assert phone.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
        prioritize = f'{path}/{card["id"]}/prioritize'
        with monkeypatch.context() as io:
            io.setattr(service, '_save_queues_locked', fail_save)
            assert phone.post(prioritize).status_code == 400
        assert phone.get(path).json()['items'] == original

        assert phone.post(prioritize).json()['items'] == expected
        assert phone.get(path).json()['items'] == expected
        assert phone.post(f'{path}/{active.id}/prioritize').status_code == 400
        assert phone.post(f'{path}/missing/prioritize').status_code == 404

        saved = service._queues_path.read_bytes()
        assert phone.post(prioritize).json()['items'] == expected
        assert service._queues_path.read_bytes() == saved

        move = f'{path}/{other["id"]}/move'
        for invalid in (0, 4, '2', 1.5, True, None):
            assert phone.post(move, json={'position': invalid}).status_code == 400
        assert phone.post(f'{path}/{active.id}/move', json={'position': 2}).status_code == 400
        with monkeypatch.context() as io:
            io.setattr(service, '_save_queues_locked', fail_save)
            assert phone.post(move, json={'position': 2}).status_code == 400
        assert phone.get(path).json()['items'] == expected

        middle = [expected[index] for index in (0, 1, 2, 4, 3)]
        assert phone.post(move, json={'position': 2}).json()['items'] == middle
        assert phone.get(path).json()['items'] == middle

    active.status = 'done'
    service._handle_item_finished('d1', active)
    assert service._pop_next_pending('d1').id == card['id']


def test_future_write_defaults_to_admin_and_loopback_can_use_it(console):
    app, auth, _ = console
    calls = []

    @app.put('/api/future-setting')
    def future_setting():
        calls.append(True)
        return {'ok': True}

    # Add before the SPA catch-all, as a future normal API route would be.
    app.router.routes.insert(0, app.router.routes.pop())
    with TestClient(app, client=('192.168.1.50', 1234)) as phone:
        assert phone.put('/api/future-setting').status_code == 401
        phone.post('/api/auth/pair', json={'token': auth.pairing_token})
        assert phone.put('/api/future-setting').status_code == 403
    assert calls == []
    with TestClient(app, client=('127.0.0.1', 1234)) as desktop:
        assert desktop.put('/api/future-setting').status_code == 200
    assert calls == [True]


@pytest.mark.parametrize('peer', ['127.0.0.1', '::1', '::ffff:127.0.0.1'])
def test_socket_loopback_needs_no_session(console, peer):
    app, _, _ = console
    with TestClient(app, client=(peer, 1234)) as client:
        assert client.get('/api/snapshot').status_code == 200
        assert client.get('/api/auth/lan-info').status_code == 200
        assert client.get('/api/auth/status').json()['can_admin'] is True


def test_remote_loopback_host_and_forwarding_cannot_elevate(console):
    app, _, _ = console
    with TestClient(app, client=('::ffff:192.168.1.50', 1234)) as client:
        headers = {'Host': '127.0.0.1:8765', 'X-Forwarded-For': '127.0.0.1',
                   'Forwarded': 'for="[::1]"', 'X-Real-IP': '::1'}
        assert client.get('/api/auth/status', headers=headers).json()['can_admin'] is False
        assert client.get('/api/snapshot', headers=headers).status_code == 401


@pytest.mark.parametrize(('origin', 'host', 'scheme', 'allowed'), [
    ('null', '192.168.1.10', 'http', False),
    ('http://192.168.1.10', '192.168.1.10:80', 'http', True),
    ('http://192.168.1.10:80', '192.168.1.10', 'http', True),
    ('http://192.168.1.10:0', '192.168.1.10', 'http', False),
    ('http://192.168.1.10', '192.168.1.10:8765', 'http', False),
    ('https://192.168.1.10:8765', '192.168.1.10:8765', 'http', False),
    ('http://192.168.1.10:8765', '192.168.1.10:8765', 'ws', True),
    ('http://192.168.1.10:99999', '192.168.1.10:99999', 'http', False),
    ('http://192.168.1.10:8765/path', '192.168.1.10:8765', 'http', False),
    ('http://192.168.1.10:8765#fragment', '192.168.1.10:8765', 'http', False),
    ('http://user@192.168.1.10:8765', '192.168.1.10:8765', 'http', False),
    ('ftp://localhost', '192.168.1.10', 'http', False),
    ('http://localhost:bad', '192.168.1.10', 'http', False),
])
def test_lan_origin_is_a_real_origin(origin, host, scheme, allowed):
    assert is_allowed_origin(origin, host_header=host, lan=True, scheme=scheme) is allowed


def test_rebinding_host_rejected_even_with_matching_origin(console):
    app, _, _ = console
    with TestClient(app) as client:
        for host in ('evil.example', '192.168.1.99', '127.0.0.1.evil.example'):
            assert client.get('/api/auth/status', headers={'Host': host, 'Origin': f'http://{host}'}).status_code == 400


def test_default_host_list_and_origin_rules_unchanged(tmp_path):
    service = _make_service(tmp_path)
    try:
        app = create_app(service)
        trusted = next(m for m in app.user_middleware if m.cls.__name__ == 'TrustedHostMiddleware')
        assert trusted.kwargs['allowed_hosts'] == ['127.0.0.1', 'localhost', '[::1]', 'testserver']
        with TestClient(app, client=('127.0.0.1', 1)) as local:
            for host in ('127.0.0.1', 'localhost', 'testserver'):
                for origin in (None, 'http://localhost:5173', 'http://127.0.0.1:9999', 'http://[::1]:5173'):
                    headers = {'Host': host}
                    if origin:
                        headers['Origin'] = origin
                    assert local.get('/api/snapshot', headers=headers).status_code == 200
            assert local.get('/api/snapshot', headers={'Origin': 'null'}).status_code == 403
            assert local.get('/api/snapshot', headers={'Origin': 'https://evil.example'}).status_code == 403
            assert local.get('/api/snapshot', headers={'Host': 'evil.example'}).status_code == 400
    finally:
        service.close()


def test_lan_pairing_and_trusted_host_follow_the_active_interface(tmp_path, monkeypatch):
    addresses = ['192.168.1.10']
    monkeypatch.setattr('yys.console.api.discover_private_ipv4_addresses', lambda **kwargs: addresses)
    service = _make_service(tmp_path)
    try:
        app = create_app(service, lan=True)
        with TestClient(app, client=('127.0.0.1', 1)) as local:
            assert addresses[0] in local.get('/api/auth/lan-info').json()['urls'][0]
            addresses[:] = ['192.168.2.20']
            assert addresses[0] in local.get('/api/auth/lan-info').json()['urls'][0]
        with TestClient(app, base_url='http://192.168.2.20', client=('192.168.2.21', 1)) as lan:
            assert lan.get('/api/auth/status').status_code == 200
            assert lan.get('/api/auth/status', headers={'Host': '192.168.1.10'}).status_code == 400
    finally:
        service.close()


def test_unicode_pairing_uses_digest_and_rate_limits(console, monkeypatch):
    app, auth, _ = console
    real_digest = auth_module.secrets.compare_digest
    calls = []
    def digest(a, b):
        calls.append(True)
        return real_digest(a, b)
    monkeypatch.setattr(auth_module.secrets, 'compare_digest', digest)
    with TestClient(app, client=('192.168.1.50', 1234)) as phone:
        for _ in range(10):
            assert phone.post('/api/auth/pair', json={'token': '错误口令🔑'}).status_code == 401
        assert phone.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 429
    assert len(calls) == 10


def test_rate_limit_storage_is_bounded_and_recovers():
    now = [0.0]
    auth = LanAuthManager(lan=True, clock=lambda: now[0])
    for n in range(auth_module._MAX_FAILURE_CLIENTS + 20):
        auth.attempt_pair('wrong', str(n))
    assert len(auth._failures) <= auth_module._MAX_FAILURE_CLIENTS
    for _ in range(10):
        auth.attempt_pair('wrong', 'phone')
    assert auth.attempt_pair(auth.pairing_token, 'phone').status_code == 429
    now[0] += 61
    assert auth.attempt_pair(auth.pairing_token, 'phone').ok
    for _ in range(auth_module._MAX_SESSIONS + 20):
        assert auth.attempt_pair(auth.pairing_token, 'phone').ok
    assert auth.session_count() == auth_module._MAX_SESSIONS


def test_session_cookie_slides_with_idle_lifetime(console):
    app, auth, _ = console
    with TestClient(app, client=('192.168.1.50', 1234)) as phone:
        phone.post('/api/auth/pair', json={'token': auth.pairing_token})
        original = phone.cookies[SESSION_COOKIE_NAME]
        for endpoint in ('/api/snapshot', '/api/auth/status'):
            cookie = phone.get(endpoint).headers['set-cookie']
            assert f'{SESSION_COOKIE_NAME}={original}' in cookie
            assert 'Max-Age=604800' in cookie
            assert 'HttpOnly' in cookie and 'SameSite=strict' in cookie and 'Path=/' in cookie
        # Pairing again must return the NEW session, not renew the old one.
        phone.post('/api/auth/pair', json={'token': auth.pairing_token})
        assert phone.cookies[SESSION_COOKIE_NAME] != original


def test_open_websocket_expires_and_restart_loses_sessions(tmp_path):
    now = [0.0]
    auth = LanAuthManager(lan=True, clock=lambda: now[0], idle_ttl_seconds=10)
    service = _make_service(tmp_path)
    app = create_app(service, auth_manager=auth)
    try:
        with TestClient(app, client=('192.168.1.50', 1234)) as phone:
            phone.post('/api/auth/pair', json={'token': auth.pairing_token})
            sid = phone.cookies[SESSION_COOKIE_NAME]
            with phone.websocket_connect('/api/ws') as ws:
                assert ws.receive_json()['type'] == 'snapshot'
                now[0] = 11
                ws.send_text('ping')
                with pytest.raises(WebSocketDisconnect) as exc:
                    ws.receive_json()
                assert exc.value.code == 1008
            fresh = LanAuthManager(lan=True)
            assert fresh.pairing_token != auth.pairing_token
            assert not fresh.validate_session(sid)
    finally:
        service.close()


@pytest.mark.parametrize('lan', [False, True])
def test_server_disables_proxy_trust_and_lan_access_logs(tmp_path, monkeypatch, capsys, lan):
    calls = []
    monkeypatch.setenv('FORWARDED_ALLOW_IPS', '*')
    monkeypatch.setattr(server, '_require_console_deps', lambda: SimpleNamespace(run=lambda app, **kw: calls.append((app, kw))))
    monkeypatch.setattr(server, 'discover_private_ipv4_addresses', lambda **kw: ['192.168.1.10'])
    server.serve(config_dir=tmp_path, lan=lan)
    app, kwargs = calls[0]
    try:
        assert kwargs['proxy_headers'] is False
        assert kwargs['forwarded_allow_ips'] == ''
        assert kwargs['access_log'] is (not lan)
        token = app.state.lan_auth.pairing_token
        output = capsys.readouterr().out
        assert output.count(token) == int(lan)
        with TestClient(app) as client:
            response = client.get(f'/?pair={token}')
            assert token not in response.text
            if lan:
                assert response.headers['referrer-policy'] == 'no-referrer'
                assert response.headers['cache-control'] == 'no-store'
        for path in tmp_path.rglob('*'):
            if path.is_file():
                assert token not in path.read_text(encoding='utf-8', errors='ignore')
        dist = Path('console/web/dist')
        for path in dist.rglob('*'):
            if path.is_file():
                assert token.encode() not in path.read_bytes()
    finally:
        app.state.console_service.close()


def test_private_address_discovery_filters_public_and_link_local(monkeypatch):
    class Socket:
        def connect(self, target): pass
        def getsockname(self): return ('10.1.2.3', 1)
        def close(self): pass
    monkeypatch.setattr(auth_module.socket, 'socket', lambda *args: Socket())
    monkeypatch.setattr(auth_module.socket, 'getaddrinfo', lambda *args: [
        (None, None, None, None, (ip, 0)) for ip in
        ('8.8.8.8', '169.254.1.1', '100.64.1.1', '127.0.0.1', '10.1.2.3', '192.168.2.3', '172.16.1.1')])
    assert auth_module.discover_private_ipv4_addresses() == ['10.1.2.3', '192.168.2.3', '172.16.1.1']


def test_real_uvicorn_lan_request_query_never_reaches_logs(tmp_path, monkeypatch, caplog, capsys):
    import http.client
    import socket
    import threading
    import time
    import uvicorn

    # Exercise serve's actual options with a real TCP request, no devices.
    def run_in_thread(app, **kwargs):
        token = app.state.lan_auth.pairing_token
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            sock.listen()
            config = uvicorn.Config(app, **{k: v for k, v in kwargs.items() if k not in ('host', 'port')},
                                    log_config=None)
            runner = uvicorn.Server(config)
            thread = threading.Thread(target=runner.run, kwargs={'sockets': [sock]}, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 5
                while not runner.started and time.monotonic() < deadline:
                    time.sleep(.01)
                assert runner.started
                conn = http.client.HTTPConnection('127.0.0.1', sock.getsockname()[1], timeout=5)
                conn.request('GET', f'/?pair={token}', headers={'Host': '127.0.0.1'})
                response = conn.getresponse()
                response.read()
                conn.close()
                assert response.status in (200, 503)
            finally:
                runner.should_exit = True
                thread.join(timeout=5)
                assert not thread.is_alive()
        assert token not in caplog.text
        for path in tmp_path.rglob('*'):
            if path.is_file():
                assert token not in path.read_text(encoding='utf-8', errors='ignore')

    caplog.set_level('INFO')
    monkeypatch.setattr(server, '_require_console_deps', lambda: SimpleNamespace(run=run_in_thread))
    monkeypatch.setattr(server, 'discover_private_ipv4_addresses', lambda **kw: ['192.168.1.10'])
    server.serve(config_dir=tmp_path, lan=True)
    # The single explicitly permitted terminal print is separate from logging.
    assert '?pair=' in capsys.readouterr().out


@pytest.mark.parametrize('task,options', [('hero_experience', {'experience_mode': 'fivefold'}),
                                          ('exploration', {'fodder': 'n'})])
def test_operator_options_use_the_device_profile_before_writing(console, tmp_path, task, options):
    app, auth, service = console
    (tmp_path / 'config.toml').write_text('', encoding='utf-8')
    service.add_device({'id': 'd1', 'serial': '127.0.0.1:16384'})
    entry = {'task': task, 'times': 1, 'options': options}
    queue = '/api/devices/d1/queue'
    rule = {'device_id': 'd1', 'target_type': 'task', 'target_key': task, 'options': options, 'auto_start': False}
    with TestClient(app, client=('192.168.1.5', 9000)) as phone:
        assert phone.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
        for url, body in ((queue, entry), ('/api/presets', {'name': '方案', 'items': [entry]}), ('/api/schedules', rule)):
            response = phone.post(url, json=body)
            assert response.status_code == 403, response.text
            assert '本机' in response.json()['detail']
        assert service.get_queue('d1') == []
        result = phone.post(queue, json={'task': task, 'times': 2})
        assert result.status_code == 200, result.text
        item = result.json()['item']
        assert phone.patch(f"{queue}/{item['id']}", json={'options': options}).status_code == 403
        assert service.get_queue('d1')[0]['options'] == {}
        preset = service.save_preset('本机方案', [entry])
        assert phone.post(f"/api/devices/d1/presets/{preset['id']}/apply").status_code == 403
    with TestClient(app, client=('127.0.0.1', 9000)) as local:
        result = local.post(queue, json=entry)
        assert result.status_code == 200, result.text
