from base64 import b64encode
from io import BytesIO
import json
from threading import Event, Thread
from unittest.mock import Mock
from urllib.request import Request

import pytest

from yys import metrics, vault, webhook_transport
from yys.cloud_sync import CloudConflict, CloudSettings, CloudSync, S3Store, WebDAVStore
from yys.console.service import ConsoleService
from yys.notifications import LockedPushVault, PushNotifications


def test_dual_stack_connect_falls_back_before_sending_and_keeps_authority(monkeypatch):
    attempts, written = [], []

    class Socket:
        def settimeout(self, _):
            pass

        def sendall(self, data):
            written.append(data)

        def makefile(self, _):
            return BytesIO(b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok')

        def close(self):
            pass

    def connect(target, _timeout):
        attempts.append(target)
        if ':' in target[0]:
            raise OSError('offline IPv6')
        return Socket()

    monkeypatch.setattr(webhook_transport.socket, 'getaddrinfo', lambda *a, **kw: [
        (23, 1, 6, '', ('2606:4700:4700::1111', 80, 0, 0)),
        (2, 1, 6, '', ('1.1.1.1', 80)),
    ])
    monkeypatch.setattr(webhook_transport.socket, 'create_connection', connect)
    request = Request('http://notify.example/receive', data=b'offline', headers={'Host': 'discard.example'})
    status, _, content = webhook_transport.exchange(request, timeout=4, max_bytes=10)
    assert status == 200 and content == b'ok' and [port for _, port in attempts] == [80, 80]
    bytes_sent = b''.join(written)
    assert b'Host: notify.example\r\n' in bytes_sent and b'discard.example' not in bytes_sent
    assert bytes_sent.count(b'POST /receive') == 1


@pytest.mark.parametrize('host', ['fe80::1%3', '2606:4700:4700::1111%25eth0'])
def test_scoped_addresses_are_rejected_without_dns(monkeypatch, host):
    monkeypatch.setattr(webhook_transport.socket, 'getaddrinfo', Mock(side_effect=AssertionError('unexpected DNS')))
    with pytest.raises(webhook_transport.WebhookAddressError, match='受限制'):
        webhook_transport._destination(host, 443, True)


def test_weak_webdav_revision_covers_the_payload_and_uses_a_conditional_put(monkeypatch):
    config = CloudSettings(url='https://dav.example/backup.yysbak')
    data, tag = b'first', 'W/"initial"'
    writes = []

    def exchange(request, **_):
        nonlocal data, tag
        if request.method == 'PUT':
            writes.append(request.get_header('If'))
            if writes[-1] != f'([{tag}])':
                return 412, {}, b''
            data, tag = request.data, 'W/"saved"'
        return 200, {'etag': tag}, data if request.method == 'GET' else b''

    monkeypatch.setattr(webhook_transport, 'exchange', exchange)
    store = WebDAVStore(config)
    before = store.head()
    assert before.startswith('sha256:')
    after = store.put(b'updated', before)
    assert (after, b'updated') == store.get()
    assert writes == ['([W/"initial"])']
    data = b'changed without a new ETag'
    with pytest.raises(CloudConflict):
        store.put(b'must not overwrite', after)
    assert len(writes) == 1


def test_webdav_without_a_validator_checks_under_server_lock(monkeypatch):
    data = b'initial'
    token = '<opaquelocktoken:test>'
    locked = False

    def exchange(request, **_):
        nonlocal data, locked
        if request.method == 'LOCK':
            locked = True
            return 200, {'lock-token': token}, b''
        if request.method == 'UNLOCK':
            assert request.get_header('Lock-token') == token
            locked = False
        if request.method == 'PUT':
            assert locked and request.get_header('If') == f'({token})'
            data = request.data
        return 200, {}, data if request.method == 'GET' else b''

    monkeypatch.setattr(webhook_transport, 'exchange', exchange)
    store = WebDAVStore(CloudSettings(url='https://dav.example/backup.yysbak'))
    assert store.put(b'updated', store.head()) == store.head()
    assert data == b'updated' and not locked


@pytest.mark.parametrize('host', ['minio.example:9443', 'oss.example'])
def test_s3_compatible_uses_pinned_transport_and_configured_region(monkeypatch, host):
    calls = []

    def exchange(request, **_):
        calls.append((request.method, request.full_url, request.get_header('If-match'),
                      request.get_header('Authorization')))
        return 200, {'etag': '"next"'}, b'archive' if request.method == 'GET' else b''

    monkeypatch.setattr(webhook_transport, 'exchange', exchange)
    config = CloudSettings(provider='s3', url=f'https://{host}', bucket='offline-test', region='cn-east-2',
                           key='backups/my file.yysbak', access_key='sample', secret_key='sample-private')
    store = S3Store(config)
    assert store.get() == ('"next"', b'archive')
    assert store.put(b'new', '"previous"') == '"next"'
    assert calls[-1][:3] == ('PUT', f'https://{host}/offline-test/backups/my%20file.yysbak', '"previous"')
    assert '/cn-east-2/s3/aws4_request' in calls[-1][3]


@pytest.fixture
def locked_dpapi(monkeypatch):
    def crypt(blob, *, decrypt):
        if decrypt and blob == b'old-windows-user':
            raise OSError('remote DPAPI scope')
        return blob

    monkeypatch.setattr(vault, '_crypt', crypt)
    monkeypatch.setattr(vault, 'available', lambda: True)
    return json.dumps({'vault': 'windows-dpapi-v1', 'protected': b64encode(b'old-windows-user').decode()})


def test_notifications_and_cloud_expose_locked_vault_and_recover_explicitly(tmp_path, locked_dpapi):
    prototype_sync = CloudSync(tmp_path, Mock(), Mock())
    notifications = PushNotifications(tmp_path)
    try:
        notifications.path.parent.mkdir(parents=True)
        notifications.path.write_text(locked_dpapi)
        prototype_sync.settings_path.write_text(locked_dpapi)
        assert notifications.view()['vault_locked'] and prototype_sync.view()['vault_locked']
        with pytest.raises(LockedPushVault):
            notifications.save({'enabled': False})
        with pytest.raises(vault.VaultLocked):
            prototype_sync.configure({'enabled': False})
        assert notifications.path.read_text() == prototype_sync.settings_path.read_text() == locked_dpapi
        assert 'vault_locked' not in notifications.save({'reset_vault': True})
        assert 'vault_locked' not in prototype_sync.configure({'reset_vault': True})
    finally:
        notifications.close()
        prototype_sync.close()


def test_cloud_quarantine_empty_secrets_and_inflight_status(tmp_path):
    started, release = Event(), Event()
    result = []

    def head():
        started.set()
        assert release.wait(3)
        return ''

    store = Mock(head=head)
    store.put.return_value = '"done"'
    sync = CloudSync(tmp_path, lambda **_: (b'proof', None), Mock(), store_factory=lambda _: store)
    try:
        sync.settings_path.parent.mkdir(parents=True)
        sync.settings_path.write_text('{damaged')
        sync.state_path.write_text('[]')
        assert sync.view()['revision'] == ''
        assert len(list(sync.settings_path.parent.glob('*.corrupt-*'))) == 2
        sync.configure({'url': 'https://dav.example/backup.yysbak', 'archive_password': 'offline-password',
                        'password': 'offline-secret'})
        assert sync.configure({'password': '', 'archive_password': ''})['has_password']
        thread = Thread(target=lambda: result.append(sync.push()))
        thread.start()
        assert started.wait(3)
        assert sync.view()['syncing']
        with pytest.raises(ValueError, match='正在运行'):
            sync.configure({'enabled': False})
        release.set()
        thread.join(3)
        assert not thread.is_alive() and result == [{'revision': '"done"'}]
        assert sync.view()['last_sync_at'] and not sync.view()['syncing']
    finally:
        release.set()
        sync.close()


@pytest.mark.parametrize('target', ['http://127.0.0.1/v1/traces', 'https://[fe80::1%25local]/v1/traces'])
def test_otlp_rejects_forbidden_destinations_before_startup(target):
    with pytest.raises(webhook_transport.WebhookAddressError):
        metrics.otlp_tracing(target)


def test_otlp_flush_and_device_metrics(tmp_path, monkeypatch):
    out = []
    monkeypatch.setattr(webhook_transport, 'exchange', lambda req, **_: out.append(req) or (200, {}, b''))
    endpoint = 'https://collector.example/v1/traces'
    provider = metrics.otlp_tracing(endpoint)
    collector = metrics.Metrics(traces=provider)
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.metrics_collector = collector
    collector.observe('yys_recognition_latency_ms', 7, device_id='offline')
    with pytest.raises(ValueError, match='标签'):
        collector.observe('yys_recognition_latency_ms', 7, **{'bad-name': 'invalid'})
    assert 'yys_recognition_latency_ms_count{device_id="offline"} 1' in collector.exposition()
    with provider.get_tracer('test').start_as_current_span('offline-test'):
        pass
    service.close()
    assert len(out) == 1 and out[0].full_url == endpoint
