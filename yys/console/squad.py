"""Coordination for a group of explicitly bound device accounts."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import RLock
from time import monotonic
from uuid import uuid4

from maaplus import CONTINUE


@dataclass(frozen=True)
class SquadMember:
    device_id: str
    account_id: str
    character_name: str
    config_digest: str = ''


@dataclass
class _Squad:
    members: tuple[SquadMember, ...]
    deadline: float
    states: dict[str, set[str]] = field(default_factory=dict)
    arrived: set[str] = field(default_factory=set)
    last_seen: dict[str, float] = field(default_factory=dict)
    done: set[str] = field(default_factory=set)
    aborted: bool = False
    generation: int = 0
    hold_since: float | None = None
    room_open: bool = False
    remote_devices: frozenset[str] = frozenset()
    lease_timeout: float = 0.0
    remote_leases: dict[str, tuple[int, float]] = field(default_factory=dict)


class SquadCoordinator:
    def __init__(self, *, clock=monotonic, ready_timeout=180, hold_timeout=900, heartbeat_timeout=300):
        self._clock = clock
        self._ready_timeout = ready_timeout
        self._hold_timeout = hold_timeout
        self._heartbeat_timeout = heartbeat_timeout
        self._lock = RLock()
        self._groups: dict[str, _Squad] = {}

    def create(self, members, *, group_id=None, remote_devices=(), lease_timeout=0):
        members = tuple(members)
        ids = {member.device_id for member in members}
        remote_devices = frozenset(remote_devices)
        if not members or len(ids) != len(members) or not remote_devices < ids:
            raise ValueError('协作队伍的设备必须各不相同')
        with self._lock:
            if group_id is not None and group_id in self._groups:
                raise ValueError('此协作会话已使用，请生成新的会话 ID')
            now = self._clock()
            for group in self._groups.values():
                self._expire(group, now)
            active = {member.device_id for group in self._groups.values() if not group.aborted
                      and len(group.done) < len(group.members) for member in group.members}
            if any(member.device_id in active for member in members):
                raise ValueError('有设备已加入正在运行的协作队伍')
            if len(self._groups) >= 128:
                settled = [key for key, group in self._groups.items()
                           if group.aborted or len(group.done) == len(group.members)]
                for key in settled[:64]:
                    self._groups.pop(key)
            group_id = group_id or uuid4().hex
            self._groups[group_id] = _Squad(members, now + self._ready_timeout,
                                          remote_devices=remote_devices, lease_timeout=lease_timeout)
            return group_id

    def _expire(self, group, now):
        if group.aborted:
            return True
        if any(now >= expires for peer, (_, expires) in group.remote_leases.items() if peer not in group.done):
            group.aborted = True
        elif len(group.arrived) < len(group.members):
            group.aborted = now >= group.deadline
        elif group.hold_since is not None:
            group.aborted = now - group.hold_since >= self._hold_timeout
        else:
            group.aborted = any(now - group.last_seen[device] >= self._heartbeat_timeout
                                for device in group.arrived - group.done)
        return group.aborted

    def abort(self, group_id):
        with self._lock:
            if group := self._groups.get(group_id):
                group.aborted = True

    def discard_unstarted(self, group_id):
        with self._lock:
            if group := self._groups.get(group_id):
                if group.arrived or group.remote_leases:
                    group.aborted = True
                else:
                    del self._groups[group_id]

    def finish(self, group_id, device_id, *, successful):
        with self._lock:
            if group := self._groups.get(group_id):
                group.done.add(device_id)
                group.aborted |= not successful

    def retire_device(self, device_id):
        """Clear unfinished group membership after its worker exits."""
        with self._lock:
            for group in self._groups.values():
                if device_id not in group.done and any(member.device_id == device_id for member in group.members):
                    group.aborted = True

    def heartbeat(self, group_id, device_id):
        with self._lock:
            group = self._groups.get(group_id)
            now = self._clock()
            if group and device_id in group.arrived and not self._expire(group, now):
                group.last_seen[device_id] = now

    def hold(self, group_id, device_id, reason, *, enabled):
        with self._lock:
            group = self._groups.get(group_id)
            if not group or group.aborted:
                return
            reasons = group.states.setdefault(device_id, set())
            if enabled and reason not in reasons:
                reasons.add(reason)
                if device_id == group.members[0].device_id and reason == 'network':
                    group.room_open = False
                if group.hold_since is None:
                    group.hold_since = self._clock()
            elif not enabled and reason in reasons:
                reasons.discard(reason)
                if not any(group.states.values()):
                    group.hold_since = None
                    group.generation += 1

    def room_ready(self, group_id, device_id, *, publish=False):
        with self._lock:
            group = self._groups.get(group_id)
            if not group or self._expire(group, self._clock()):
                return False
            if publish and group.members[0].device_id == device_id:
                group.room_open = True
            return group.room_open

    def member_snapshot(self, group_id, device_id):
        with self._lock:
            group = self._groups.get(group_id)
            if not group:
                return {'arrived': False, 'held': [], 'finished': False, 'aborted': True, 'room_open': False}
            self._expire(group, self._clock())
            finished = device_id in group.done
            return {'arrived': device_id in group.arrived, 'held': sorted(group.states.get(device_id, ())),
                    'finished': finished, 'aborted': group.aborted,
                    'room_open': group.members[0].device_id == device_id and group.room_open}

    def renew_remote(self, group_id, device_id, sequence, state):
        with self._lock:
            group = self._groups.get(group_id)
            now = self._clock()
            if not group or device_id not in group.remote_devices or self._expire(group, now):
                return
            previous_sequence, _ = group.remote_leases.get(device_id, (0, 0))
            if sequence <= previous_sequence:
                return
            group.remote_leases[device_id] = (sequence, now + group.lease_timeout)
            if state['aborted']:
                group.aborted = True
                return
            if state['arrived']:
                group.arrived.add(device_id)
                group.last_seen[device_id] = now
            if state['finished']:
                group.done.add(device_id)
            old_holds, new_holds = set(group.states.get(device_id, ())), set(state['held'])
            for reason in new_holds - old_holds:
                self.hold(group_id, device_id, reason, enabled=True)
            for reason in old_holds - new_holds:
                self.hold(group_id, device_id, reason, enabled=False)
            if group.members[0].device_id == device_id:
                group.room_open = state['room_open'] and 'network' not in new_holds

    def accepts_config(self, group_id, device_id, digest):
        with self._lock:
            group = self._groups.get(group_id)
            return bool(group and any(member.device_id == device_id and member.config_digest == digest
                                      for member in group.members))

    def state(self, group_id, device_id='', *, arrive=False):
        with self._lock:
            group = self._groups.get(group_id)
            if not group or group.aborted:
                return 'aborted', 0, 0.0
            now = self._clock()
            if self._expire(group, now):
                elapsed = now - group.hold_since if group.hold_since is not None else 0.0
                return 'aborted', group.generation, elapsed
            if arrive and any(member.device_id == device_id for member in group.members):
                group.arrived.add(device_id)
            if device_id in group.arrived:
                group.last_seen[device_id] = now
            if len(group.arrived) < len(group.members):
                return 'joining', group.generation, 0.0
            if group.hold_since is not None:
                elapsed = now - group.hold_since
                return 'hold', group.generation, elapsed
            if any(peer != device_id for peer in group.done):
                return 'finished', group.generation, 0.0
            return 'ready', group.generation, 0.0


_member = ContextVar('squad_member', default=None)


@contextmanager
def scope(coordinator, group_id, device_id):
    binding = (coordinator, group_id, device_id) if coordinator and group_id else None
    if binding:
        coordinator.heartbeat(group_id, device_id)
    token = _member.set(binding)
    try:
        yield
    finally:
        _member.reset(token)


def bound():
    return _member.get() is not None


def hold(reason, *, enabled):
    if binding := _member.get():
        coordinator, group_id, device_id = binding
        coordinator.hold(group_id, device_id, reason, enabled=enabled)


def state(*, arrive=False):
    if binding := _member.get():
        coordinator, group_id, device_id = binding
        return coordinator.state(group_id, device_id, arrive=arrive)
    return 'ready', 0, 0.0


def room_ready(*, publish=False):
    if binding := _member.get():
        coordinator, group_id, device_id = binding
        return coordinator.room_ready(group_id, device_id, publish=publish)
    return True


def round_boundary(*, suspend=None, resume=None, buff_wait=15):
    suspended = False
    status, generation, elapsed = state()
    while status in ('joining', 'hold'):
        if suspend is not None and elapsed >= buff_wait and not suspended:
            yield from suspend()
            suspended = True
        yield CONTINUE
        status, generation, elapsed = state()
    if suspended and status == 'ready' and resume is not None:
        yield from resume()
    return status, generation
