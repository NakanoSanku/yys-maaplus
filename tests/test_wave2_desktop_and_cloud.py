from io import BytesIO
import os
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from yys import backup_crypto, webhook_transport
from yys.adb import AdbError
from yys.cloud_sync import CloudConflict, S3Store, WebDAVStore
from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.emulator_power import EmulatorPower
from yys.tray import tray_instance
from yys.window_manager import layout_rects


class _S3ResponseError(Exception):
    def __init__(self, status):
        self.response = {'ResponseMetadata': {'HTTPStatusCode': status}}


class _Object:
    def __init__(self):
        self.content = b''
        self.revision = ''
        self.writes = 0

    def stored(self):
        if not self.revision:
            raise _S3ResponseError(404)
        return {'ETag': self.revision}

    def put(self, content, expected):
        if expected != (self.revision or '*'):
            raise _S3ResponseError(412)
        self.writes += 1
        self.content, self.revision = content, f'"rev-{self.writes}"'
        return {'ETag': self.revision}

    def head_object(self, **kwargs):
        return self.stored()

    def get_object(self, **kwargs):
        return {**self.stored(), 'Body': BytesIO(self.content)}

    def put_object(self, *, Body, IfMatch=None, IfNoneMatch=None, **kwargs):
        return self.put(Body, IfMatch or IfNoneMatch)


@pytest.mark.parametrize('provider', ['webdav', 's3'])
def test_cloud_adapters_roundtrip_and_conflict(tmp_path, monkeypatch, provider):
    remote = _Object()

    def offline_webdav(request, **options):
        expected = request.get_header('If-match') or request.get_header('If-none-match')
        try:
            if request.method == 'PUT':
                record = remote.put(request.data, expected)
            else:
                record = remote.stored()
        except _S3ResponseError as error:
            return error.response['ResponseMetadata']['HTTPStatusCode'], {}, b''
        return 200, {'etag': record['ETag']}, remote.content if request.method == 'GET' else b''

    monkeypatch.setattr(webhook_transport, 'exchange', offline_webdav)
    service = ConsoleService(tmp_path)
    try:
        sync = service.cloud_sync
        sync.store_factory = lambda cfg: WebDAVStore(cfg) if provider == 'webdav' else S3Store(cfg, remote)
        config = {'archive_password': 'offline-test-only', 'provider': provider}
        config.update({'url': 'https://storage.example/user/backup.yysbak'} if provider == 'webdav' else
                      {'bucket': 'unit-test-bucket', 'access_key': 'offline-access', 'secret_key': 'offline-secret'})
        assert 'archive_password' not in sync.configure(config)
        first = sync.push()['revision']
        assert remote.content.startswith(backup_crypto.MAGIC)
        preview = sync.restore()
        assert preview['revision'] == first
        remote.put(remote.content, first)
        with pytest.raises(CloudConflict):
            sync.restore(dry_run=False, revision=first)
        with pytest.raises(CloudConflict):
            sync.push()
        assert sync.restore(dry_run=False, revision=sync.restore()['revision'])['revision'] == remote.revision
        assert sync.push()['revision'] == remote.revision and remote.writes == 3
    finally:
        service.close()


@pytest.mark.parametrize('enabled', [False, True])
def test_metrics_are_explicit_and_local_by_default(tmp_path, monkeypatch, enabled):
    monkeypatch.setenv('YYS_METRICS', 'local' if enabled else '')
    monkeypatch.delenv('YYS_OTLP_ENDPOINT', raising=False)
    service = ConsoleService(tmp_path)
    app = create_app(service)
    try:
        with TestClient(app, client=('127.0.0.1', 8765)) as client:
            if enabled:
                collector = app.state.metrics
                collector.count('yys_ticks_total')
                collector.observe('yys_capture_latency_ms', 1.4)
                collector.gauge('yys_resource_balance', 30, resource='stamina')
            result = client.get('/metrics')
            assert result.status_code == (200 if enabled else 404)
            if enabled:
                assert 'version=0.0.4' in result.headers['content-type']
                assert 'yys_ticks_total 1\n' in result.text
                assert 'yys_capture_latency_ms_bucket{le="+Inf"} 1\n' in result.text
                assert 'yys_capture_latency_ms_count 1\n' in result.text
                assert 'yys_resource_balance{resource="stamina"} 30\n' in result.text
        with TestClient(app, client=('192.0.2.55', 8765)) as client:
            assert client.get('/metrics').status_code == 404
    finally:
        service.close()


def test_power_idle_grace_and_fps_restoration(tmp_path, monkeypatch):
    monkeypatch.setattr('yys.bootstrap.lease_directory', lambda: tmp_path / 'leases')
    tick = 0
    calls = []
    instance = SimpleNamespace(vendor='mumu', index=2, running=True)

    class Vendor:
        def frame_rate(self, index, value=None):
            calls.append((index, value))
            return 60 if value is None else value

    power = EmulatorPower(tmp_path, resolver=lambda *args, **kwargs: (Vendor(), instance), clock=lambda: tick)
    device = SimpleNamespace(serial='127.0.0.1:15555', identity='wave2-demo-' + uuid4().hex, id='demo',
                             enabled=True, safe_mode=False)
    try:
        power.configure({'enabled': True, 'idle_seconds': 60}, confirm=True)
        power._poll(lambda: [device], lambda _: 'idle')
        assert calls == []
        tick += 60
        power._poll(lambda: [device], lambda _: 'idle')
        assert calls == [(2, None), (2, 15)]
        power.before_start(device)
        assert calls[-1] == (2, 60)
        assert not power.standby.read()
    finally:
        power.close()


def test_emulator_recovery_restarts_only_after_an_opted_in_daemon_timeout(tmp_path, monkeypatch):
    calls = []
    now = 100.0
    address = '127.0.0.1:15555'
    instance = SimpleNamespace(index=2, running=True, address=address)
    adapter = SimpleNamespace(restart=lambda index: calls.append(('restart', index)),
                              launch=lambda index: calls.append(('launch', index)), adb_path=lambda: 'vendor-adb.exe')
    power = EmulatorPower(tmp_path, resolver=lambda *args, **kwargs: (adapter, instance), clock=lambda: now)
    def boot_id(path, serial):
        calls.append(('boot_id', path, serial))
        return '87a52aba-3302-4864-9877-a42ef1972466'

    monkeypatch.setattr('yys.emulator_power.read_boot_id', boot_id)
    monkeypatch.setattr('yys.emulator_power.wait_for_boot', lambda path, serial, **kw: calls.append((path, serial, kw)))
    device = SimpleNamespace(id='demo', identity='offline-device', serial=address, adb_path='fallback-adb.exe')
    hung = AdbError('DAEMON_HUNG', '超时')
    try:
        assert not power.recover_unreachable(device, hung)
        power.configure({'restart_on_daemon_hang': True}, confirm=True)
        assert not power.recover_unreachable(device, AdbError('DEVICE_UNAUTHORIZED', '未授权'))
        assert calls == []
        assert power.recover_unreachable(device, hung)
        assert not power.recover_unreachable(device, hung)
        assert calls == [('boot_id', 'vendor-adb.exe', address), ('restart', 2),
                         ('vendor-adb.exe', address, {'previous_boot_id': '87a52aba-3302-4864-9877-a42ef1972466'})]

        now += 600
        instance.running = False
        assert power.recover_unreachable(device, hung)
        assert calls[-2:] == [('launch', 2), ('vendor-adb.exe', address, {})]
    finally:
        power.close()


@pytest.mark.skipif(os.name != 'nt', reason='Windows tray mutex')
def test_second_tray_open_uses_existing_mutex(tmp_path, monkeypatch):
    from yys import tray

    port = 20000 + uuid4().int % 10000
    opened = []
    monkeypatch.setattr(tray, '_console_is_running', lambda url: True)
    monkeypatch.setattr(tray.webbrowser, 'open', opened.append)
    with tray_instance(port) as acquired:
        assert acquired
        with tray_instance(port) as second:
            assert not second
        assert tray.run(port=port, workspace=tmp_path / 'must-not-start') == 0
        assert opened == [f'http://127.0.0.1:{port}']
        assert not (tmp_path / 'must-not-start').exists()
    with tray_instance(port) as reopened:
        assert reopened


def test_window_grid_respects_non_primary_monitor_coordinates():
    assert list(layout_rects((-801, 150, 0, 750), 4, 'grid')) == [
        (-801, 150, 400, 300), (-401, 150, 401, 300), (-801, 450, 400, 300), (-401, 450, 401, 300),
    ]
