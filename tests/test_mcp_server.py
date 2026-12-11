from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import sqlite3
import subprocess
import sys
from threading import Event

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from yys.console.api import create_app
from yys.console.safety import approve_config
from yys.console.service import ConsoleService
from yys.mcp_server import LEGACY, MODERN, TOOLS, ProtocolServer, workspace_id
from yys.remote_bot import Inbound


def request(method, params=None, *, identity=1):
    frame = {'jsonrpc': '2.0', 'method': method, 'params': params or {}}
    if identity is not None:
        frame['id'] = identity
    return json.dumps(frame)


def ready(call, *, control=False):
    protocol = ProtocolServer(call, allow_control=control)
    versions = protocol.handle(request('initialize', {'protocolVersion': LEGACY[0]}))
    assert versions['result']['protocolVersion'] == LEGACY[0]
    assert protocol.handle(request('notifications/initialized', identity=None)) is None
    return protocol


def test_readonly_has_no_write_tool_and_cannot_call_one():
    seen = []
    protocol = ready(lambda *args: seen.append(args))
    catalog = protocol.handle(request('tools/list'))['result']['tools']
    assert {tool['name'] for tool in catalog} == {name for name, schema in TOOLS.items() if not schema[3]}
    assert all(tool['annotations']['readOnlyHint'] for tool in catalog)
    for name, (_, _, _, control) in TOOLS.items():
        if control:
            params = {'name': name}
            assert protocol.handle(request('tools/call', params))['error']['code'] == -32602
            assert protocol.handle(request('tools/call', params, identity=None)) is None
    assert not seen


@pytest.mark.parametrize('name', TOOLS)
def test_rpc_calls_every_advertised_tool(name):
    _, _, required, control = TOOLS[name]
    args = {key: 'offline' for key in required}
    called = []
    content = {'ok': True}
    if name == 'capture_device_frame':
        content |= {'image': b64encode(b'cached frame').decode('ascii'), 'mime_type': 'image/png'}

    def call(tool, arguments):
        called.append((tool, arguments))
        return content

    protocol = ready(call, control=control)
    result = protocol.handle(request('tools/call', {'name': name, 'arguments': args}))['result']
    assert called == [(name, args)]
    assert result['structuredContent']['ok'] and not result['isError']
    if name == 'capture_device_frame':
        assert result['content'][1]['type'] == 'image'
        assert 'image' not in result['structuredContent']


def test_modern_discovery_and_resource_read_are_stateless():
    protocol = ProtocolServer(lambda name, args: {'tool': name, 'args': args})
    output = protocol.handle(request('server/discover'))['result']
    assert output['supportedVersions'] == [MODERN]
    assert output['resultType'] == 'complete'
    meta = {'io.modelcontextprotocol/protocolVersion': MODERN}
    page = protocol.handle(request('resources/list', {'_meta': meta}))['result']
    assert {row['uri'] for row in page['resources']} == {'yys://fleet', 'yys://requirements'}
    data = protocol.handle(request('resources/read', {'uri': 'yys://requirements', '_meta': meta}))['result']
    assert json.loads(data['contents'][0]['text'])['tool'] == 'read_requirements_status'
    meta['io.modelcontextprotocol/protocolVersion'] = '1999-01-01'
    assert protocol.handle(request('tools/list', {'_meta': meta}))['error']['code'] == -32022


def test_rpc_accepts_null_objects_for_optional_params_and_arguments():
    protocol = ready(lambda name, args: {'tool': name, 'args': args})
    ping = protocol.handle(json.dumps({'jsonrpc': '2.0', 'id': 2, 'method': 'ping', 'params': None}))
    assert ping['result'] == {}
    page = protocol.handle(json.dumps({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/list', 'params': None}))
    assert page['result']['tools']
    result = protocol.handle(request('tools/call', {'name': 'get_fleet_status', 'arguments': None}))['result']
    assert result['structuredContent']['args'] == {}
    for params in ({'name': 'capture_device_frame', 'arguments': None}, {'name': 'get_fleet_status', 'arguments': []}):
        assert protocol.handle(request('tools/call', params))['error']['code'] == -32602


def test_console_bridge_checks_workspace_body_approval_and_device(tmp_path):
    cfg = tmp_path / 'config.toml'
    raw = 'schema_version = 1\n[device]\nauto_repair_display = true\n'
    cfg.write_text(raw, encoding='utf-8')
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.add_device({'id': 'demo', 'name': '模拟设备', 'serial': 'offline-mcp', 'config_file': 'config.toml'})
    with TestClient(create_app(service, owns_service=True)) as client:
        address = '/api/mcp/tool'
        payload = {'workspace': workspace_id(tmp_path), 'name': 'get_fleet_status', 'arguments': {}}
        assert client.post(address, json={**payload, 'workspace': 'other'}).status_code == 409
        fleet = client.post(address, json=payload).json()
        assert fleet['devices'][0]['id'] == 'demo'
        assert 'serial' not in fleet['devices'][0]
        tool = {**payload, 'name': 'enqueue_task', 'arguments': {'device_id': 'demo', 'task': 'mail'}}
        assert client.post(address, json=tool).status_code == 400
        tool['allow_control'] = True
        assert client.post(address, json={**tool, 'arguments': {**tool['arguments'], 'options': {}}}).status_code == 400
        assert client.post(address, json=tool).status_code == 403
        assert service.get_queue('demo') == []
        approve_config(cfg, raw)
        response = client.post(address, json=tool)
        assert response.is_success and response.json()['task'] == 'mail', response.text
        assert service.get_queue('demo')[0]['status'] == 'pending'
        assert service.audit.page(source='mcp')['items'][0]['action'] == 'enqueue-task'
        # A malicious path presented as a run identifier never reaches the file lookup.
        profile = {**payload, 'name': 'get_run_profile', 'arguments': {'device_id': 'demo', 'run_id': '../config'}}
        assert client.post(address, json=profile).status_code == 400


def test_mcp_and_bot_run_share_the_devices_safe_mode_gate(tmp_path):
    from .test_console_control_races import SAFE

    config = tmp_path / 'config.toml'
    raw = SAFE.replace('[guards]', 'auto_repair_display=true\n[guards]')
    config.write_text(raw, encoding='utf-8')
    approve_config(config, raw)
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *_a, **_kw: None)
    service.add_device({'id': 'demo', 'serial': 'fake', 'safe_mode': True})
    args = {'device_id': 'demo', 'task': 'mail'}
    with TestClient(create_app(service, owns_service=True)) as client:
        payload = {'workspace': workspace_id(tmp_path), 'name': 'enqueue_task', 'arguments': args, 'allow_control': True}
        response = client.post('/api/mcp/tool', json=payload)
        assert response.status_code == 400 and 'device.auto_repair_display' in response.json()['detail']
        policy = {'enabled': True, 'allowed_chat_ids': ['localchat'], 'allowed_user_ids': ['operator']}
        reply = service.remote_bots.commands.dispatch(Inbound('telegram', 'operator', 'localchat', 'safe', '/run mail'), policy)
        assert reply.status == 400 and 'device.auto_repair_display' in reply.text
        assert service.get_queue('demo') == []


def test_mcp_requires_configuration_approval_for_the_actual_bound_account(tmp_path):
    from .test_accounts import account
    from .test_console_control_races import SAFE

    config = tmp_path / 'a.toml'
    config.write_text(SAFE, encoding='utf-8')
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *_a, **_kw: None)
    service.add_device({'id': 'demo', 'serial': 'fake'})
    service.update_device('demo', {'accounts': {'a': account('a')}, 'confirm_account_switch': True})
    args = {'device_id': 'demo', 'task': 'mail', 'account_id': 'a'}
    with TestClient(create_app(service, owns_service=True)) as client:
        payload = {'workspace': workspace_id(tmp_path), 'name': 'enqueue_task', 'arguments': args, 'allow_control': True}
        response = client.post('/api/mcp/tool', json=payload)
        assert response.status_code == 403 and 'account_switch.login_id' in response.json()['detail']
        policy = {'enabled': True, 'allowed_chat_ids': ['localchat'], 'allowed_user_ids': ['operator']}
        reply = service.remote_bots.commands.dispatch(Inbound('telegram', 'operator', 'localchat', 'account', '/run mail'), policy)
        assert reply.status == 403 and not service.get_queue('demo')
        approve_config(config, SAFE)
        assert client.post('/api/mcp/tool', json=payload).json()['account_id'] == 'a'


def test_mcp_smoke_uses_and_validates_the_registry_adb_path(tmp_path, monkeypatch):
    from yys import smoke

    config = tmp_path / 'config.toml'
    config.write_text('[device]\nadb_path="foreign.exe"\nlive_check_serials=["offline"]\n', encoding='utf-8')
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *_a, **_kw: None)
    service.add_device({'id': 'demo', 'serial': 'offline', 'adb_path': 'local/adb.exe'})
    runs = []

    def probe(settings, **kwargs):
        runs.append((settings.device, kwargs))
        return {'passed': True}

    monkeypatch.setattr(smoke, 'run', probe)
    payload = {'workspace': workspace_id(tmp_path), 'name': 'trigger_smoke', 'arguments': {'device_id': 'demo'},
               'allow_control': True}
    with TestClient(create_app(service, owns_service=True)) as client:
        assert client.post('/api/mcp/tool', json=payload).json()['passed']
        device, options = runs[0]
        assert device.adb_path == str(tmp_path / 'local/adb.exe') and options['serial'] == 'offline'
        assert device.live_check_serials == ('offline',) and options['output'].is_relative_to(tmp_path)
        service._devices['demo'].adb_path = '../outside/adb.exe'
        assert client.post('/api/mcp/tool', json=payload).status_code == 400
        assert len(runs) == 1


def test_mcp_returns_a_retryable_error_for_an_unavailable_history_database(tmp_path, monkeypatch):
    service = ConsoleService(tmp_path, start_scheduler=False)

    def unavailable(**_args):
        raise sqlite3.OperationalError('database locked at private path')

    monkeypatch.setattr(service, 'list_history', unavailable)
    payload = {'workspace': workspace_id(tmp_path), 'name': 'list_run_history', 'arguments': None}
    with TestClient(create_app(service, owns_service=True)) as client:
        response = client.post('/api/mcp/tool', json=payload)
        assert response.status_code == 503 and response.json()['detail'] == '控制台数据库暂时不可用'


@pytest.mark.parametrize('initial', ('missing', 'stale'))
def test_mcp_and_bot_coalesce_the_same_device_capture(tmp_path, monkeypatch, initial):
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.add_device({'id': 'demo', 'name': '本地回放', 'serial': 'fake'})
    output = BytesIO()
    Image.new('RGB', (1280, 720), (20, 30, 40)).save(output, 'PNG')
    png = output.getvalue()
    stale = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    snapshot = [(png, stale) if initial == 'stale' else (None, '')]
    monkeypatch.setattr(service, 'get_screenshot_png', lambda *_: snapshot[0])
    started, finish = Event(), Event()
    captures = []

    def capture(device_id, *, use_task_frame):
        assert use_task_frame
        captures.append(device_id)
        started.set()
        assert finish.wait(5)
        snapshot[0] = png, datetime.now(timezone.utc).isoformat()

    monkeypatch.setattr(service, 'capture_screenshot', capture)
    policy = {'enabled': True, 'allowed_chat_ids': ['localchat'], 'allowed_user_ids': ['operator']}
    with TestClient(create_app(service, owns_service=True)) as client:
        body = {'workspace': workspace_id(tmp_path), 'name': 'capture_device_frame', 'arguments': {'device_id': 'demo'}}
        endpoint = '/api/mcp/tool'
        invalid = {**body, 'arguments': {'device_id': 'demo', 'fresh': 'false'}}
        assert client.post(endpoint, json=invalid).status_code == 400
        cached = {**body, 'arguments': {'device_id': 'demo', 'fresh': False}}
        old = client.post(endpoint, json=cached)
        if initial == 'stale':
            assert old.json()['age_seconds'] >= 3600
        else:
            assert old.status_code == 400
        assert not captures
        with ThreadPoolExecutor(max_workers=2) as jobs:
            mcp = jobs.submit(client.post, endpoint, json=body)
            assert started.wait(5)
            bot = jobs.submit(service.remote_bots.commands.dispatch,
                              Inbound('telegram', 'operator', 'localchat', 'photo', '/shot DEMO'), policy)
            finish.set()
            result = mcp.result(5)
            reply = bot.result(5)
        assert result.is_success and result.json()['age_seconds'] < 5
        assert reply.status == 200 and reply.age_seconds < 5
        assert client.post(endpoint, json=body).json()['age_seconds'] < 5
        assert captures == ['demo']


def test_failed_capture_stays_throttled_until_retry_window(tmp_path, monkeypatch):
    from yys.console import remote_frames

    service = ConsoleService(tmp_path, start_scheduler=False)
    service.add_device({'id': 'demo', 'name': '回放', 'serial': 'fake'})
    attempts, wall = [], [100.0]
    monkeypatch.setattr(service, 'get_screenshot_png', lambda *_: (None, ''))
    monkeypatch.setattr(service, 'capture_screenshot', lambda device_id, *, use_task_frame: attempts.append(device_id))
    monkeypatch.setattr(remote_frames, 'monotonic', lambda: wall[0])
    try:
        service.remote_frames.get('demo')
        wall[0] = 102.99
        service.remote_frames.get('demo')
        assert attempts == ['demo']
        wall[0] = 103
        service.remote_frames.get('demo')
        assert attempts == ['demo', 'demo']
    finally:
        service.close()


def test_remote_frames_read_the_current_task_frame_while_its_tick_lock_is_busy(tmp_path, monkeypatch):
    from maaplus import DONE
    from types import SimpleNamespace

    from yys import bootstrap
    from yys.tasks import find_task
    from .test_console_control_races import build_service

    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    entered, finish = Event(), Event()

    def register(app, settings, **_kwargs):
        def run(_tick):
            entered.set()
            assert finish.wait(5)
            return DONE

        return {'mail': (app.task(find_task('mail').name, run), SimpleNamespace(settings=settings.mail))}

    service = build_service(tmp_path, monkeypatch, register=register)
    try:
        service.enqueue('d1', task='mail')
        service.start_device('d1')
        assert entered.wait(5)
        png, stamp, age = service.remote_frames.get('d1')
        assert png.startswith(b'\x89PNG\r\n\x1a\n') and stamp and age < 5
    finally:
        finish.set()
        service.close()


def test_remote_frames_can_retry_immediately_when_the_first_task_frame_is_pending(monkeypatch):
    from types import SimpleNamespace

    from yys.console import remote_frames

    stale = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    snapshot = [(b'cached', stale)]
    attempts = []

    def capture(_device_id, *, use_task_frame):
        assert use_task_frame
        attempts.append(True)
        if len(attempts) == 1:
            return {'captured': False, 'reason': 'task_frame_pending'}
        snapshot[0] = b'active-frame', datetime.now(timezone.utc).isoformat()
        return {'captured': True}

    service = SimpleNamespace(get_screenshot_png=lambda *_: snapshot[0], capture_screenshot=capture)
    frames = remote_frames.RemoteFrames(service)
    monkeypatch.setattr(remote_frames, 'monotonic', lambda: 10.0)
    assert frames.get('demo')[0] == b'cached'
    assert frames.get('demo')[0] == b'active-frame'


def test_cli_stdio_has_no_non_protocol_output(tmp_path):
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/REQUIREMENTS.md').write_text('- [x] \x60REQ-T1\x60 完成\n- [ ] \x60REQ-T2\x60 待办\n', encoding='utf-8')
    messages = '\n'.join((
        request('initialize', {'protocolVersion': LEGACY[0]}),
        request('notifications/initialized', identity=None),
        request('tools/list', identity=2),
        request('tools/call', {'name': 'read_requirements_status'}, identity=3),
        request('tools/call', {'name': 'enqueue_task'}, identity=4),
    ))
    process = subprocess.run(
        [sys.executable, '-m', 'yys', 'mcp', '--config-dir', str(tmp_path)],
        input=messages.encode(), capture_output=True, timeout=25, check=True,
    )
    records = [json.loads(line) for line in process.stdout.splitlines()]
    assert [record['id'] for record in records] == [1, 2, 3, 4]
    assert records[2]['result']['structuredContent']['accepted'] == 1
    assert records[2]['result']['structuredContent']['total'] == 2
    assert records[3]['error']['code'] == -32602
