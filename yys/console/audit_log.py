"""Append locally authenticated administrative receipts without retaining request bodies."""

from base64 import b64decode, b64encode
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
from secrets import token_bytes
from threading import RLock
from uuid import uuid4

from .. import vault
from ..paths import within_project


AUDIT_DAY = re.compile(r'\d{4}-\d{2}-\d{2}\.jsonl\Z')
_LABEL = re.compile(r'[a-z][a-z._-]{0,47}\Z')
_SOURCE = re.compile(r'(?:loopback|mcp|(?:lan|shortcut):[a-f0-9]{16}|bot:[a-z0-9_-]{1,48})\Z')
_TARGET = re.compile(r'[A-Za-z0-9_.:-]{0,160}\Z')
_LOCK = RLock()
_CHUNK_BYTES = 8192

HTTP_ACTIONS = {
    ('POST', '/api/config'): 'config.save',
    ('POST', '/api/config/from-example'): 'config.create',
    ('POST', '/api/config/profiles'): 'config.profile',
    ('POST', '/api/config/apply-profile'): 'config.profile',
    ('POST', '/api/config/migrate'): 'config.migrate',
    ('PUT', '/api/notifications'): 'notifications.save',
    ('PUT', '/api/bots/{provider}'): 'bot.configure',
    ('POST', '/api/backup/import'): 'backup.import',
    ('POST', '/api/backup/export'): 'backup.export',
    ('PUT', '/api/backup/cloud'): 'backup.cloud-config',
    ('POST', '/api/backup/cloud/push'): 'backup.cloud-push',
    ('POST', '/api/backup/cloud/restore'): 'backup.cloud-restore',
    ('PUT', '/api/plugins/events/{event_id}'): 'event.save',
    ('POST', '/api/plugins/events/{event_id}/approve'): 'event.approve',
    ('DELETE', '/api/plugins/events/{event_id}'): 'event.delete',
    ('POST', '/api/packs/install'): 'pack.install',
    ('POST', '/api/packs/{pack_id}/rollback'): 'pack.rollback',
    ('POST', '/api/devices/{device_id}/journals/pending'): 'journal.resolve',
    ('POST', '/api/devices'): 'device.add',
    ('PATCH', '/api/devices/{device_id}'): 'device.update',
    ('DELETE', '/api/devices/{device_id}'): 'device.delete',
    ('POST', '/api/devices/{device_id}/queue/clear'): 'queue.clear',
    ('POST', '/api/devices/{device_id}/queue/catch-up'): 'queue.catch-up',
    ('PUT', '/api/stats/daily-goals'): 'goals.save',
    ('DELETE', '/api/devices/{device_id}/queue/{item_id}'): 'queue.remove',
    ('POST', '/api/devices/{device_id}/queue'): 'queue.enqueue',
    ('POST', '/api/devices/{device_id}/manual-hold/dismiss'): 'queue.dismiss-hold',
    ('POST', '/api/devices/{device_id}/start'): 'queue.start',
    ('POST', '/api/devices/{device_id}/input'): 'device.remote-input',
    ('POST', '/api/devices/{device_id}/capture-tour'): 'device.capture-tour',
    ('POST', '/api/devices/{device_id}/recordings/{session_id}/steps'): 'device.recording-input',
    ('POST', '/api/devices/{device_id}/repair-display'): 'device.repair-display',
    ('POST', '/api/devices/{device_id}/repair-adb'): 'device.repair-adb',
    ('POST', '/api/squads/launch'): 'squad.launch',
    ('PUT', '/api/cluster'): 'cluster.configure',
    ('POST', '/api/cluster/squads'): 'cluster.launch',
    ('PUT', '/api/emulators/power'): 'emulator.power-config',
    ('POST', '/api/emulators/windows'): 'emulator.windows',
    ('DELETE', '/api/emulators/power/standby/{device_id}'): 'emulator.clear-standby',
    ('POST', '/api/emulators/{vendor}/{index}/launch'): 'emulator.launch',
    ('POST', '/api/emulators/{vendor}/{index}/stop'): 'emulator.stop',
    ('POST', '/api/emulators/{vendor}/{index}/restart'): 'emulator.restart',
    ('POST', '/api/emulators/{vendor}/{index}/hide'): 'emulator.hide',
    ('POST', '/api/emulators/{vendor}/{index}/repair-display'): 'emulator.repair-display',
    ('POST', '/api/auth/revoke-all'): 'session.revoke',
    ('POST', '/api/auth/shortcuts'): 'shortcut.issue',
    ('DELETE', '/api/auth/shortcuts/{token_id}'): 'shortcut.revoke',
    ('POST', '/api/quick/presets/{preset_id}'): 'shortcut.run',
    ('POST', '/api/quick/pause'): 'shortcut.pause',
    ('POST', '/api/quick/stop'): 'shortcut.stop',
    ('POST', '/api/schedules/guild-week'): 'schedule.guild-week',
    **{('POST', f'/api/global/{action}'): f'fleet.{action}' for action in ('start', 'pause', 'resume', 'skip', 'stop')},
}


def _json(item):
    return json.dumps(item, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def _timestamp(value):
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    return stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)


def _newest_lines(path):
    with path.open('rb') as stream:
        offset = stream.seek(0, 2)
        remainder = b''
        while offset:
            size = min(_CHUNK_BYTES, offset)
            offset -= size
            stream.seek(offset)
            remainder, *lines = (stream.read(size) + remainder).split(b'\n')
            yield from (line for line in reversed(lines) if line)
            if len(remainder) > _CHUNK_BYTES:
                raise ValueError('审计日志记录尺寸无效')
        if remainder:
            yield remainder


def source_from_session(token):
    return 'lan:' + sha256(token.encode('utf-8')).hexdigest()[:16]


class AuditLog:
    def __init__(self, workspace, *, clock=lambda: datetime.now(timezone.utc)):
        self.directory = Path(workspace) / '.maaplus/console/audit'
        self.key_path = self.directory.with_name('audit-key.json')
        self.clock = clock

    def _key(self, *, create):
        if not self.key_path.exists():
            if not create:
                raise ValueError('审计日志缺少验签密钥')
            value = token_bytes(32)
            encoded = b64encode(value).decode('ascii')
            payload = _json(vault.wrap({'secret_key': encoded}))
            self.key_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                fd = os.open(self.key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                return self._key(create=False)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            return value
        if self.key_path.stat().st_size > 16384:
            raise ValueError('审计验签密钥格式无效')
        payload, _ = vault.unwrap(json.loads(self.key_path.read_text('utf-8')))
        value = b64decode(payload.get('secret_key', ''), validate=True)
        if len(value) != 32:
            raise ValueError('审计验签密钥格式无效')
        return value

    def record(self, source, action, *, target='', status=200):
        if (not _SOURCE.fullmatch(source) or not _LABEL.fullmatch(action)
                or not _TARGET.fullmatch(target) or type(status) is not int or not 100 <= status <= 599):
            raise ValueError('审计记录字段无效')
        timestamp = self.clock().astimezone(timezone.utc)
        body = {'id': uuid4().hex, 'at': timestamp.isoformat(timespec='milliseconds'), 'source': source,
                'action': action, 'target': target, 'status': status}
        with _LOCK:
            key = self._key(create=True)
            row = {**body, 'signature': hmac.new(key, _json(body), 'sha256').hexdigest()}
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.directory / f'{timestamp.date():%Y-%m-%d}.jsonl'
            if path.is_symlink():
                raise ValueError('审计日志路径无效')
            with within_project(path, self.directory).open('ab') as output:
                output.write(_json(row) + b'\n')
                output.flush()
                os.fsync(output.fileno())
        return body

    def page(self, *, source='', action='', since='', until='', limit=100, offset=0):
        if (source and not _SOURCE.fullmatch(source) or action and not _LABEL.fullmatch(action)
                or type(limit) is not int or not 1 <= limit <= 1000 or type(offset) is not int or offset < 0):
            raise ValueError('审计筛选条件无效')
        start = _timestamp(since) if since else datetime.min.replace(tzinfo=timezone.utc)
        end = _timestamp(until) if until else datetime.max.replace(tzinfo=timezone.utc)
        if start >= end:
            raise ValueError('审计起止时间无效')

        result, invalid, matched = [], 0, 0
        with _LOCK:
            paths = sorted((path for path in self.directory.glob('*.jsonl') if AUDIT_DAY.fullmatch(path.name)
                            and not path.is_symlink()), reverse=True)
            if paths:
                key = self._key(create=False)
                for path in paths:
                    for line in _newest_lines(within_project(path, self.directory)):
                        try:
                            body = json.loads(line)
                            signature = body.pop('signature')
                            if not hmac.compare_digest(signature, hmac.new(key, _json(body), 'sha256').hexdigest()):
                                raise ValueError('审计记录签名无效')
                            stamp = _timestamp(body['at'])
                        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
                            invalid += 1
                            continue
                        if (not start <= stamp < end or (source and body['source'] != source)
                                or (action and body['action'] != action)):
                            continue
                        matched += 1
                        if matched > offset:
                            result.append(body)
                        if len(result) > limit:
                            return {'items': result[:limit], 'next_offset': offset + limit, 'invalid': invalid}
        return {'items': result, 'next_offset': None, 'invalid': invalid}
