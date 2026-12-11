from datetime import datetime, timedelta, timezone
import json
import os

from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.audit_log import AuditLog, source_from_session
from yys.console.service import ConsoleService
from yys.maintenance import run_cleanup


def test_audit_detects_changed_receipt_and_filters_retained_rows(tmp_path):
    instant = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
    audit = AuditLog(tmp_path, clock=lambda: instant)
    source = source_from_session('offline-session-credential')
    audit.record('loopback', 'queue.clear', target='demo')
    instant += timedelta(minutes=1)
    stamped = audit.record(source, 'queue.start', target='demo')
    rows = audit.page(since='2026-12-09T12:01:00+00:00', limit=1)
    assert rows['items'] == [stamped] and rows['next_offset'] is None
    day, = audit.directory.glob('*.jsonl')
    raw = day.read_bytes()
    assert b'offline-session-credential' not in raw
    day.write_bytes(raw.replace(b'queue.clear', b'queue.remove'))
    after = AuditLog(tmp_path).page()
    assert after['invalid'] == 1 and after['items'] == [stamped]


def test_config_approval_is_audited_without_config_text_and_exports(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False)
    with TestClient(create_app(service, owns_service=True)) as client:
        response = client.post('/api/config', json={'raw_toml': '# confidential marker\nschema_version = 1',
                                                     'confirmed': True})
        assert response.is_success and response.json()['saved']
        result = client.get('/api/audit?action=config.approve').json()
        assert len(result['items']) == 1
        assert result['items'][0]['source'] == 'loopback'
        exported = client.get('/api/audit?action=config.approve&format=jsonl')
        assert json.loads(exported.content)['action'] == 'config.approve'
        day, = service.audit.directory.glob('*.jsonl')
        assert b'confidential marker' not in day.read_bytes()


def test_cleanup_prunes_only_old_dated_audit_files(tmp_path):
    now = datetime(2026, 12, 9, 21, tzinfo=timezone.utc)
    ancient = now - timedelta(days=91)
    audit = AuditLog(tmp_path, clock=lambda: ancient)
    audit.record('loopback', 'event.delete')
    day, = audit.directory.glob('*.jsonl')
    os.utime(day, (ancient.timestamp(), ancient.timestamp()))
    other = audit.directory / 'local-notes.jsonl'
    other.write_text('example')
    os.utime(other, (ancient.timestamp(), ancient.timestamp()))

    root = tmp_path / '.maaplus'
    planned = run_cleanup(root, dry_run=True, now=now.timestamp())
    assert any('console' in description and 'audit' in description for description in planned.actions)
    assert day.exists()
    run_cleanup(root, now=now.timestamp())
    assert not day.exists()
    assert other.is_file() and audit.key_path.is_file()
