"""Two real loopback HTTP consoles coordinating workers backed by offline runtimes."""

from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest

from yys.console.cluster import MAX_BODY, PEER_PATH, Peer
from yys.console.squad import SquadCoordinator, SquadMember


TOKEN = 'local-offline-test-asset-token-only'


def _serve(workspace, port, node, task_key):
    import uvicorn
    from maaplus import App, CONTINUE, DONE

    from yys import bootstrap
    from yys.console import cluster, squad, worker
    from yys.console.api import create_app
    from yys.console.safety import approve_config
    from yys.console.service import ConsoleService
    from yys.handlers.common import HandlerResult, Status
    from yys.tasks import find_task
    from .test_console_worker_logs import _FakeRuntime

    cluster._RETRY_SECONDS, cluster._LEASE_SECONDS = .1, 2.5
    workspace = Path(workspace)
    workspace.mkdir(parents=True)
    bootstrap.lease_directory = lambda: workspace / 'leases'
    leader = node == 'a'
    other = 'b' if leader else 'a'
    role = 'leader' if leader else 'member'
    raw = (f'[device]\nserial="fake-{node}"\ninterval_ms=30\n[guards]\nauto_login=false\nrestart_on_disconnect=false\n'
           + (f'[team]\nrole="{role}"\nsize=2\ndungeon="魂土"\n' if task_key == 'team'
              else f'[qiling]\nmode="{role}"\ntarget="镇墓兽"\n') +
           f'trusted_friends=["角色{other}"]\n')
    raw += 'create_room=true\nauto_invite=true\n' if leader else 'accept_invites="auto_trusted"\n'
    config = workspace / 'config.toml'
    config.write_text(raw, encoding='utf-8')
    approve_config(config, raw)
    trace = workspace / 'room-events.jsonl'
    sent = set()

    def observe(event):
        if event not in sent:
            sent.add(event)
            with trace.open('a', encoding='utf-8') as file:
                file.write(json.dumps(event) + '\n')

    def register(app, settings, **_):
        result = HandlerResult(Status.COMPLETED, '核对模拟角色', {'account_verified': True})

        def task(_tick):
            phase = squad.state()[0]
            if phase == 'aborted':
                observe('peer-lease-expired')
                return DONE
            if phase == 'ready' and squad.room_ready(publish=leader):
                observe('room-open' if leader else 'room-seen')
            return CONTINUE

        return {
            'account_switch': (app.task(find_task('account_switch').name, lambda _: DONE), SimpleNamespace(result=result)),
            task_key: (app.task(find_task(task_key).name, task), SimpleNamespace(completed=0, settings=getattr(settings, task_key))),
        }

    worker.register_tasks = register
    service = ConsoleService(workspace, start_scheduler=False, discovery_runner=lambda *_a, **_kw: None,
                             app_builder=lambda **kwargs: App.from_runtime(_FakeRuntime(), trace=kwargs['trace']))
    service.add_device({'id': 'same-slot', 'name': '模拟器' + node, 'serial': 'fake-' + node,
        'accounts': {'main': {'channel': '网易', 'login_id': 'offline-' + node, 'server': '测试',
                              'role': '角色' + node, 'config_file': 'config.toml'}}, 'confirm_account_switch': True})
    app = create_app(service, owns_service=True)
    uvicorn.run(app, host='127.0.0.1', port=int(port), access_log=False, proxy_headers=False)


def _port():
    with closing(socket.socket()) as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def _request(port, method, path, payload=None, *, headers=None, raw=None):
    connection = HTTPConnection('127.0.0.1', port, timeout=3)
    try:
        body = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else None)
        connection.request(method, path, body, {'Content-Type': 'application/json', **(headers or {})})
        with connection.getresponse() as response:
            data = response.read()
            return response.status, json.loads(data)
    finally:
        connection.close()


def _wait_until(condition, timeout=8):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        try:
            if condition():
                return True
        except (OSError, ValueError):
            pass
        sleep(.05)
    return False


@pytest.mark.parametrize('task', ['team', 'qiling'])
def test_pair_sync_expiring_peer_and_bearer_boundaries_across_two_console_processes(tmp_path, task):
    ports = {'a': _port(), 'b': _port()}
    while ports['b'] == ports['a']:
        ports['b'] = _port()
    script = 'import sys; from tests.test_cross_host_cluster import _serve; _serve(*sys.argv[1:])'
    headers = {'Authorization': 'Bearer ' + TOKEN, 'X-YYS-Node': 'b'}
    processes = {}
    try:
        for node, port in ports.items():
            command = [sys.executable, '-X', 'utf8', '-c', script, str(tmp_path / node), str(port), node, task]
            processes[node] = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        for node, port in ports.items():
            assert _wait_until(lambda: _request(port, 'GET', '/api/cluster')[0] == 200), (node, processes[node].poll())
            peer = 'b' if node == 'a' else 'a'
            response = _request(port, 'PUT', '/api/cluster', {'node_id': node, 'allow_loopback': True,
                'peers': [{'node_id': peer, 'host': '127.0.0.1', 'port': ports[peer], 'token': TOKEN}]})
            assert response[0] == 200 and TOKEN not in str(response)

        assert _request(ports['a'], 'POST', PEER_PATH, {'version': 1, 'fleet': True})[0] == 401
        assert _request(ports['a'], 'POST', PEER_PATH, {'version': 1, 'fleet': True},
                        headers={**headers, 'X-YYS-Node': 'unlisted'})[0] == 401
        assert _request(ports['a'], 'POST', '/api/global/start', {}, headers=headers)[0] == 403
        assert _request(ports['a'], 'POST', PEER_PATH, raw=b'0' * (MAX_BODY + 1), headers=headers)[0] == 413
        assert _request(ports['a'], 'POST', PEER_PATH, {'version': True, 'fleet': True}, headers=headers)[0] == 400
        fleet = _request(ports['a'], 'GET', '/api/cluster/fleet')
        assert fleet[0] == 200
        assert fleet[1]['enabled'] and fleet[1]['sessions'] == []
        assert [[row['name'] for row in host['devices']] for host in fleet[1]['hosts']] == [['模拟器a'], ['模拟器b']]

        session = {'session': uuid4().hex, 'task': task, 'times': 1, 'members': [
            {'node_id': node, 'device_id': 'same-slot', 'account_id': 'main', 'character_name': '角色' + node}
            for node in ('a', 'b')
        ]}
        assert _request(ports['a'], 'POST', '/api/cluster/squads', session)[0] == 200
        leader_events = tmp_path / 'a/room-events.jsonl'
        member_events = tmp_path / 'b/room-events.jsonl'
        assert not leader_events.exists()
        assert _request(ports['b'], 'POST', '/api/cluster/squads', session)[0] == 200
        assert _wait_until(lambda: 'room-open' in leader_events.read_text('utf-8'))
        assert _wait_until(lambda: 'room-seen' in member_events.read_text('utf-8'))
        fleet = _request(ports['a'], 'GET', '/api/cluster/fleet')
        assert fleet[1]['sessions'] == [{'id': session['session'], 'state': 'ready',
                                        'local_device_id': 'same-slot', 'peer_nodes': ['b']}]
        processes['b'].terminate()
        processes['b'].wait(5)
        assert _wait_until(lambda: 'peer-lease-expired' in leader_events.read_text('utf-8'))
        fleet = _request(ports['a'], 'GET', '/api/cluster/fleet')
        assert fleet[1]['hosts'][1] == {'node_id': 'b', 'reachable': False, 'devices': []}
        assert fleet[1]['sessions'][0]['state'] == 'aborted'
        audit_status, audit = _request(ports['a'], 'GET', '/api/audit')
        assert audit_status == 200 and audit['invalid'] == 0
        assert [(row['source'], row['action'], row['status']) for row in audit['items']] == [
            ('loopback', 'cluster.launch', 200), ('loopback', 'cluster.configure', 200),
        ]
        receipts = list((tmp_path / 'a/.maaplus/console/audit').glob('*.jsonl'))
        assert receipts and all(TOKEN.encode('ascii') not in receipt.read_bytes() for receipt in receipts)
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
            process.wait(5)


@pytest.mark.parametrize('address', ['example.invalid', '8.8.8.8', '169.254.169.254', '0.0.0.0', '127.0.0.1', 'fe80::1'])
def test_peer_whitelist_rejects_non_lan_or_undeclared_loopback_destinations(address):
    with pytest.raises(ValueError):
        Peer.from_dict({'node_id': 'peer', 'host': address, 'port': 8765, 'token': TOKEN}, allow_loopback=False)


def test_peer_authorization_requires_both_the_bound_address_and_the_bearer():
    from yys.console.cluster import ClusterBridge

    bridge = ClusterBridge(SimpleNamespace(pool=SimpleNamespace(squads=SquadCoordinator())))
    config = bridge.configure({'node_id': 'local', 'peers': [
        {'node_id': 'peer', 'host': '192.168.100.2', 'port': 8765, 'token': TOKEN},
    ]})
    assert config['enabled'] and TOKEN not in str(config)
    assert bridge.authorize('192.168.100.2', 'peer', 'Bearer ' + TOKEN) is not None
    assert bridge.authorize('192.168.100.3', 'peer', 'Bearer ' + TOKEN) is None
    assert bridge.authorize('192.168.100.2', 'peer', 'Bearer ' + 'x' * 32) is None


def test_cluster_launch_rolls_back_its_queue_before_and_after_a_start_failure(tmp_path, monkeypatch):
    from yys.console.safety import approve_config
    from yys.console.service import ConsoleService

    config = tmp_path / 'config.toml'
    raw = '[team]\nrole="leader"\nsize=2\ndungeon="魂土"\ncreate_room=true\nauto_invite=true\ntrusted_friends=["同伴"]\n'
    config.write_text(raw, encoding='utf-8')
    approve_config(config, raw)
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *_a, **_kw: None)
    try:
        service.add_device({'id': 'local', 'serial': 'stub', 'accounts': {'main': {'channel': '网易',
            'login_id': 'stub', 'server': '测试', 'role': '队长', 'config_file': 'config.toml'}}, 'confirm_account_switch': True})
        service.cluster.configure({'node_id': 'a', 'peers': [
            {'node_id': 'b', 'host': '192.168.100.2', 'port': 8765, 'token': TOKEN},
        ]})
        monkeypatch.setattr(service.cluster, '_poll', lambda: None)
        payload = {'session': uuid4().hex, 'task': 'team', 'times': 1, 'members': [
            {'node_id': 'a', 'device_id': 'local', 'account_id': 'main', 'character_name': '队长'},
            {'node_id': 'b', 'device_id': 'remote', 'account_id': 'main', 'character_name': '同伴'},
        ]}

        def blocked(*_):
            raise OSError('rollback rehearsal')

        with monkeypatch.context() as isolated:
            isolated.setattr(service, '_save_queues_locked', blocked)
            with pytest.raises(OSError, match='rollback rehearsal'):
                service.cluster.launch(payload)
        assert not service.get_queue('local') and not service.cluster.bindings

        monkeypatch.setattr(service, 'start_device', blocked)
        with pytest.raises(OSError, match='rollback rehearsal'):
            service.cluster.launch(payload)
        assert not service.get_queue('local')
        assert service.pool.squads.state(payload['session'])[0] == 'aborted'
    finally:
        service.close()


def test_stale_peer_heartbeat_cannot_extend_its_lease_even_during_a_hold():
    clock = [0.0]
    squads = SquadCoordinator(clock=lambda: clock[0])
    members = (SquadMember('local', 'account', '本机'), SquadMember('peer', 'account', '同伴'))
    session = squads.create(members, remote_devices={'peer'}, lease_timeout=3)
    assert squads.state(session, 'local', arrive=True)[0] == 'joining'
    peer = {'arrived': True, 'held': ['resources'], 'finished': False, 'aborted': False, 'room_open': True}
    squads.renew_remote(session, 'peer', 1, peer)
    assert squads.state(session, 'local')[0] == 'hold'
    assert not squads.room_ready(session, 'local')  # Only the leader can announce the room.
    clock[0] = 2
    squads.renew_remote(session, 'peer', 1, peer)
    clock[0] = 3
    assert squads.state(session, 'local')[0] == 'aborted'
    assert squads.create(members) != session
