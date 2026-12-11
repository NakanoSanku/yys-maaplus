"""Bounded replay reads and ownership checks use only offline archives and services."""
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from yys import replay_bundle


CAPTURE = Path('tests/fixtures/live/courtyard/courtyard_main.png')


def picture():
    return next(CAPTURE.parent.glob('*.png')).read_bytes()


def test_single_archive_and_html_retain_safe_finite_events(tmp_path):
    archive = tmp_path / 'feedback.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED) as output:
        output.writestr('report/evidence.jsonl', '\n'.join((
            json.dumps({'event': 'navigation.scene', 'scene': 'COURTYARD'}),
            json.dumps({'event': 'recognition', 'hit': False, 'score': float('inf')}),
        )))
        output.writestr('report/images/frame.png', picture())
    frame, = replay_bundle.read_frames(archive)
    html = replay_bundle.html_for([frame])
    assert 'COURTYARD' in html and 'Infinity' not in html
    assert 'Content-Security-Policy' in html and 'sha256-' in html


def test_normal_archive_is_rejected_when_exceeding_configured_member_bound(tmp_path, monkeypatch):
    archive = tmp_path / 'feedback.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED) as output:
        output.writestr('report/summary.json', '{}')
        output.writestr('report/images/frame.png', picture())
    monkeypatch.setattr(replay_bundle, '_MAX_IMAGE_BYTES', 1024)
    with pytest.raises(ValueError, match='条目超出'):
        replay_bundle.read_frames(archive)


def test_directory_frames_are_checked_before_decoding_pixels(tmp_path, monkeypatch):
    (tmp_path / 'images').mkdir()
    (tmp_path / 'summary.json').write_text('{}')
    (tmp_path / 'images/frame.png').write_bytes(picture())
    monkeypatch.setattr(replay_bundle, '_MAX_PIXELS', 100)
    with pytest.raises(ValueError, match='像素'):
        replay_bundle.read_frames(tmp_path)


def test_replay_releases_previous_recognition_on_every_capture(monkeypatch):
    from yys import replay_device

    trace = []
    frame = object()

    def clear_cache():
        trace.append('clear')
        return True

    def load(path):
        trace.append(path)
        return frame

    monkeypatch.setattr(replay_device, 'load_frame', load)
    native = SimpleNamespace(tasker=SimpleNamespace(clear_cache=clear_cache))
    device = replay_device.ReplayDevice(native, [replay_device.Step('frame.png', advance='hold')])
    assert device.screenshot() is device.screenshot() is frame
    assert trace == ['clear', 'frame.png', 'clear']


def test_lan_replay_requires_registered_run_owner_and_security_headers(tmp_path):
    from fastapi.testclient import TestClient
    from yys.console.api import create_app
    from yys.console.auth import LanAuthManager
    from yys.console.history import append_queue_history
    from yys.console.service import ConsoleService

    run = 'abc123def0'
    report = tmp_path / '.maaplus/runs' / run / 'failures/report'
    (report / 'images').mkdir(parents=True)
    (report / 'summary.json').write_text('{}')
    (report / 'images/frame.png').write_bytes(picture())
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.add_device({'id': 'owner', 'serial': 'offline-owner'})
    service.add_device({'id': 'other', 'serial': 'offline-other'})
    append_queue_history(tmp_path, {'id': 'attempt-1', 'run_id': run, 'device_id': 'owner', 'task': 'mail'})
    auth = LanAuthManager(lan=True)
    app = create_app(service, owns_service=True, lan=True, auth_manager=auth)
    with TestClient(app, client=('192.168.1.5', 42321)) as client:
        assert client.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
        endpoint = f'/api/runs/{run}/replay-bundle'
        assert client.get(endpoint).status_code == 404
        assert client.get(endpoint, params={'device_id': 'other'}).status_code == 404
        response = client.get(endpoint, params={'device_id': 'owner', 'inline': 'true'})
        assert response.status_code == 200
        assert response.headers['X-Content-Type-Options'] == 'nosniff'
        assert 'frame-ancestors' in response.headers['Content-Security-Policy']
