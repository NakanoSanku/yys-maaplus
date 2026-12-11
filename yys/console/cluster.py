"""Authenticated squad state exchange between explicitly paired LAN consoles."""

from dataclasses import dataclass, field
from hashlib import sha256
from hmac import compare_digest
from http.client import HTTPConnection, HTTPException as TransportError
from ipaddress import ip_address
import json
import re
from threading import Event, RLock, Thread
from time import monotonic

from ..tasks import find_task, validate_task_times
from .auth import is_private_ip
from .squad import SquadMember


PEER_PATH = '/api/cluster/peer'
VERSION = 1
MAX_BODY = 16 * 1024
_MAX_PEERS = 8
_MAX_SESSIONS = 8
_RETRY_SECONDS = 1.0
_LEASE_SECONDS = 18.0
_HTTP_TIMEOUT = .8
_ID = re.compile(r'[A-Za-z0-9_-]{1,80}', re.ASCII)
_SESSION_ID = re.compile(r'[0-9a-f]{32}')
_DIGEST = re.compile(r'[0-9a-f]{64}')
_TOKEN = re.compile(r'[A-Za-z0-9_-]{32,128}', re.ASCII)
_HOLDS = frozenset({'resources', 'network', 'cut_in', 'manual'})
_STATE_KEYS = frozenset({'arrived', 'held', 'finished', 'aborted', 'room_open'})
_HEARTBEAT_KEYS = frozenset({'version', 'session', 'agreement', 'sequence', 'state'})


def _valid(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _host(value):
    if not isinstance(value, str) or '%' in value:
        raise ValueError('同伴地址必须为数字 IP')
    address = ip_address(value)
    return getattr(address, 'ipv4_mapped', None) or address


def _json(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True, ensure_ascii=False, allow_nan=False).encode('utf-8')


def _heartbeat(payload):
    if (not isinstance(payload, dict) or payload.keys() != _HEARTBEAT_KEYS
            or type(payload['version']) is not int or payload['version'] != VERSION
            or not _valid(_SESSION_ID, payload['session']) or not _valid(_DIGEST, payload['agreement'])
            or type(payload['sequence']) is not int or not 0 < payload['sequence'] <= 2**53 - 1):
        raise ValueError('协作心跳格式无效')
    state = payload['state']
    if (not isinstance(state, dict) or state.keys() != _STATE_KEYS
            or any(type(state[key]) is not bool for key in _STATE_KEYS - {'held'})
            or not isinstance(state['held'], list) or len(state['held']) > len(_HOLDS)
            or any(not isinstance(reason, str) or reason not in _HOLDS for reason in state['held'])):
        raise ValueError('协作队员状态无效')
    return payload


@dataclass(frozen=True)
class Peer:
    node_id: str
    host: str
    port: int
    token: str = field(repr=False)

    @classmethod
    def from_dict(cls, row, *, allow_loopback):
        if (not isinstance(row, dict) or row.keys() != {'node_id', 'host', 'port', 'token'}
                or not _valid(_ID, row['node_id']) or not _valid(_TOKEN, row['token'])
                or type(row['port']) is not int or not 1 <= row['port'] <= 65535):
            raise ValueError('可信同伴配置无效')
        address = _host(row['host'])
        if not (is_private_ip(address) or (allow_loopback and address.is_loopback)):
            raise ValueError('同伴地址不属于允许的局域网')
        return cls(row['node_id'], str(address), row['port'], row['token'])

    def request(self, own_node, payload):
        # A validated IP literal with a fixed route. HTTPConnection does not follow redirects or proxies.
        connection = HTTPConnection(self.host, self.port, timeout=_HTTP_TIMEOUT)
        try:
            connection.request('POST', PEER_PATH, _json(payload), headers={
                'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json', 'X-YYS-Node': own_node,
            })
            with connection.getresponse() as response:
                if response.status != 200:
                    return None
                data = response.read(MAX_BODY + 1)
            if len(data) > MAX_BODY:
                return None
            return json.loads(data)
        except (OSError, TransportError, ValueError, RecursionError):
            return None
        finally:
            connection.close()


@dataclass
class _Binding:
    session: str
    agreement: str
    device_id: str
    remotes: dict[str, str]
    sequence: int = 0
    ended_at: float | None = None


class ClusterBridge:
    def __init__(self, service):
        self.service = service
        self.squads = service.pool.squads
        self.lock = RLock()
        self.node_id = ''
        self.peers: dict[str, Peer] = {}
        self.bindings: dict[str, _Binding] = {}
        self.stop = Event()
        self.thread = None

    def configure(self, payload):
        if (not isinstance(payload, dict) or payload.keys() - {'node_id', 'peers', 'allow_loopback'}
                or not _valid(_ID, payload.get('node_id')) or not isinstance(payload.get('peers'), list)
                or len(payload['peers']) > _MAX_PEERS or type(payload.get('allow_loopback', False)) is not bool):
            raise ValueError('请指定本机节点和可信同伴')
        node = payload['node_id']
        peers = [Peer.from_dict(row, allow_loopback=payload.get('allow_loopback', False)) for row in payload['peers']]
        by_id = {peer.node_id: peer for peer in peers}
        if (node in by_id or len(by_id) != len(peers) or len({peer.token for peer in peers}) != len(peers)
                or len({(peer.host, peer.port) for peer in peers}) != len(peers)):
            raise ValueError('节点、地址和令牌必须各不相同')
        with self.lock:
            if self.stop.is_set():
                raise RuntimeError('控制台已关闭')
            if (self.node_id, self.peers) != (node, by_id):
                for session in self.bindings:
                    self.squads.abort(session)
                self.bindings.clear()
                self.node_id, self.peers = node, by_id
            return self.status()

    def status(self):
        with self.lock:
            return {'node_id': self.node_id, 'enabled': bool(self.node_id and self.peers),
                    'peers': [{'node_id': peer.node_id, 'host': peer.host, 'port': peer.port} for peer in self.peers.values()]}

    def authorize(self, source, node, credential):
        scheme, _, token = (credential or '').partition(' ')
        if scheme.lower() != 'bearer' or not _valid(_TOKEN, token) or not _valid(_ID, node):
            return None
        try:
            source = str(_host(source))
        except ValueError:
            return None
        with self.lock:
            peer = self.peers.get(node)
            if peer and peer.host == source and compare_digest(peer.token, token):
                return peer
        return None

    def _members(self, payload):
        if (not isinstance(payload, dict) or payload.keys() != {'session', 'task', 'times', 'members'}
                or not _valid(_SESSION_ID, payload['session']) or payload['task'] not in ('team', 'qiling')
                or not isinstance(payload['members'], list)
                or len(payload['members']) not in ((2, 3) if payload['task'] == 'team' else (2,))):
            raise ValueError('跨机协作支持组队御魂或契灵，请指定共同会话和队员')
        members = payload['members']
        for row in members:
            if (not isinstance(row, dict) or row.keys() != {'node_id', 'device_id', 'account_id', 'character_name'}
                    or not all(_valid(_ID, row[key]) for key in ('node_id', 'device_id', 'account_id'))
                    or not isinstance(row['character_name'], str) or not 1 <= len(row['character_name']) <= 32
                    or not row['character_name'].isprintable() or row['character_name'] != row['character_name'].strip()):
                raise ValueError('队员必须指定已绑定设备、账号和游戏昵称')
        nodes = {row['node_id'] for row in members}
        if (len(nodes) != len(members) or self.node_id not in nodes or nodes - {self.node_id} - self.peers.keys()
                or len({row['character_name'] for row in members}) != len(members)):
            raise ValueError('每个可信节点仅能绑定一位独立游戏角色')
        return members

    def launch(self, payload):
        service = self.service
        with service._lifecycle_lock:
            if service._closed:
                raise RuntimeError('控制台已关闭')
            with service._config_lock, service._lock, self.lock:
                rows = self._members(payload)
                task, times, session = (payload[key] for key in ('task', 'times', 'session'))
                if type(times) is not int or times <= 0:
                    raise ValueError('请为全队指定正整数挑战次数')
                validate_task_times(task, times)
                if len(self.bindings) >= _MAX_SESSIONS:
                    raise ValueError('跨机协作会话已达上限')
                index, row = next((i, row) for i, row in enumerate(rows) if row['node_id'] == self.node_id)
                spec = find_task(task)
                device, account, config, local = service._prepare_squad_member(spec, times, row, leader=index == 0,
                                                                               size=len(rows))
                friends = {row['character_name'] for row in (rows[1:] if index == 0 else rows[:1])}
                if set(config.trusted_friends) != friends:
                    raise ValueError('可信好友需与跨机队伍中的角色对应')
                target = config.dungeon if task == 'team' else (config.target, config.targets)
                agreement = sha256(_json({**payload, 'target': target})).hexdigest()
                remotes = {row['node_id']: 'peer:' + row['node_id'] + ':' + row['device_id'] for row in rows
                           if row['node_id'] != self.node_id}
                members = [local if i == index else SquadMember(remotes[row['node_id']], row['account_id'], row['character_name'])
                           for i, row in enumerate(rows)]
                self.squads.create(members, group_id=session, remote_devices=remotes.values(), lease_timeout=_LEASE_SECONDS)
                binding = _Binding(session, agreement, local.device_id, remotes)
                self.bindings[session] = binding
                item = service._make_item(spec, times, {}, '', '')
                item.account_id, item.squad_id = account.id, session
                queue = service._queues.setdefault(device.id, [])
                queue.append(item)
                try:
                    snapshot = service._save_queues_locked()[device.id]
                except BaseException:
                    queue.pop()
                    del self.bindings[session]
                    self.squads.discard_unstarted(session)
                    raise
                service.broadcaster.publish({'type': 'queue_updated', 'device_id': device.id, 'items': snapshot})
                if self.thread is None:
                    self.thread = Thread(target=self._poll, name='yys-cluster-heartbeat', daemon=True)
                    self.thread.start()
            try:
                service.start_device(device.id)
            except BaseException:
                self.squads.abort(session)
                with service._lock:
                    unclaimed = next((row for row in service._queues[device.id] if row.id == item.id and row.status == 'pending'), None)
                    if unclaimed is not None:
                        with service._queue_edit(device.id):
                            service._queues[device.id].remove(unclaimed)
                raise
        return {'session': session, 'state': 'joining', 'members': rows}

    def _snapshot(self, binding):
        binding.sequence += 1
        return {'version': VERSION, 'session': binding.session, 'agreement': binding.agreement,
                'sequence': binding.sequence, 'state': self.squads.member_snapshot(binding.session, binding.device_id)}

    def _accept(self, peer, payload):
        _heartbeat(payload)
        binding = self.bindings.get(payload['session'])
        if not binding or peer.node_id not in binding.remotes:
            raise KeyError('协作会话不存在')
        if binding.agreement != payload['agreement']:
            self.squads.abort(binding.session)
            raise ValueError('两端协作约定或游戏目标不一致')
        self.squads.renew_remote(binding.session, binding.remotes[peer.node_id], payload['sequence'], payload['state'])
        return binding

    def exchange(self, peer, payload):
        with self.lock:
            if self.peers.get(peer.node_id) != peer or self.stop.is_set():
                raise PermissionError('可信同伴授权已失效')
            if (not isinstance(payload, dict) or payload.keys() != {'version', 'fleet'}
                    or type(payload['version']) is not int or payload['version'] != VERSION or payload['fleet'] is not True):
                return self._snapshot(self._accept(peer, payload))
        return {'version': VERSION, 'devices': self._local_fleet()}

    def _poll(self):
        while not self.stop.is_set():
            requests = []
            now = monotonic()
            with self.lock:
                node = self.node_id
                for session, binding in list(self.bindings.items()):
                    payload = self._snapshot(binding)
                    if payload['state']['aborted'] or payload['state']['finished']:
                        if binding.ended_at is None:
                            binding.ended_at = now
                        elif now - binding.ended_at > _LEASE_SECONDS:
                            del self.bindings[session]
                            continue
                    requests.extend((self.peers[peer], payload) for peer in binding.remotes)
            for peer, payload in requests:
                if self.stop.is_set():
                    return
                with self.lock:
                    if self.node_id != node or self.peers.get(peer.node_id) != peer or payload['session'] not in self.bindings:
                        continue
                if (reply := peer.request(node, payload)) is not None:
                    with self.lock:
                        if self.peers.get(peer.node_id) == peer and isinstance(reply, dict) and reply.get('session') == payload['session']:
                            try:
                                self._accept(peer, reply)
                            except (KeyError, ValueError):
                                continue
            self.stop.wait(_RETRY_SECONDS)

    def _local_fleet(self):
        return [dict(id=row['id'], name=str(row['name'])[:120], state=row['worker'].get('state', 'idle'),
                     pending_count=row['pending_count']) for row in self.service.list_devices()[:32]]

    def fleet(self):
        with self.lock:
            node, peers = self.node_id, tuple(self.peers.values())
            sessions = [{'id': binding.session, 'state': self.squads.state(binding.session)[0],
                         'local_device_id': binding.device_id, 'peer_nodes': list(binding.remotes)}
                        for binding in self.bindings.values()]
        hosts = [{'node_id': node, 'reachable': True, 'devices': self._local_fleet()}]
        for peer in peers:
            with self.lock:
                if self.node_id != node or self.peers.get(peer.node_id) != peer or self.stop.is_set():
                    continue
            reply = peer.request(node, {'version': VERSION, 'fleet': True})
            rows = reply.get('devices') if isinstance(reply, dict) and reply.get('version') == VERSION else None
            devices = []
            if isinstance(rows, list) and len(rows) <= 32:
                devices = [{key: row[key] for key in ('id', 'name', 'state', 'pending_count')}
                           for row in rows if isinstance(row, dict) and _valid(_ID, row.get('id'))
                           and isinstance(row.get('name'), str) and len(row['name']) <= 120
                           and isinstance(row.get('state'), str) and len(row['state']) <= 32
                           and type(row.get('pending_count')) is int and row['pending_count'] >= 0]
            hosts.append({'node_id': peer.node_id, 'reachable': isinstance(rows, list), 'devices': devices})
        return {'enabled': bool(node and peers), 'hosts': hosts, 'sessions': sessions}

    def close(self):
        self.stop.set()
        with self.lock:
            for session in self.bindings:
                self.squads.abort(session)
        if self.thread is not None:
            self.thread.join(timeout=2)
