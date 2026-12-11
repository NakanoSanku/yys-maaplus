"""FastAPI HTTP, WebSocket, history asset safety, and SPA serving tests."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.models import now_dt
from yys.console.service import ConsoleService


def test_device_history_retains_attempts_and_scoped_logs_after_clearing(tmp_path, monkeypatch):
    import json
    from yys.console import service as service_module
    from yys.console.auth import LanAuthManager
    from yys.console.history import load_queue_history
    from yys.console.models import QueueItem

    def no_run_scan(*args, **kwargs):
        raise AssertionError('Loading the result list should not scan run directories')

    monkeypatch.setattr(service_module, 'scan_run_history', no_run_scan)
    svc = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *args, **kwargs: None)
    svc.add_device({'id': 'd1', 'serial': 'fake1'})
    svc.add_device({'id': 'd2', 'serial': 'fake2'})
    run_id = 'af1234567890abcd'
    recorded = {'times': 2, 'options': {'chapter': 28, 'difficulty_mode': 'hard'}}
    failed = QueueItem(id='same', task='exploration', task_name='探索', status='failed', completed=1,
                       progress_target=2, error='探索点击首领后 5 秒内未确认入战',
                       started_at='2026-11-20T05:00:00+07:00', finished_at='2026-11-20T05:00:10+07:00',
                       run_id=run_id, attempt_id='first', run_parameters=recorded,
                       confirmed_challenge={'chapter': 28, 'difficulty_mode': 'hard'})
    second = QueueItem(id=failed.id, task='mail', task_name='领取邮箱', status='done', attempt_id='second')
    foreign = QueueItem(id='foreign', task='mail', task_name='领取邮箱', status='done', attempt_id='outside')
    own_run = tmp_path / '.maaplus/runs' / run_id
    own_run.mkdir(parents=True)
    (own_run / 'run.jsonl').write_text(json.dumps({
        'timestamp': failed.finished_at, 'task': failed.task_name, 'event': 'task.failed', 'level': 'ERROR',
        'key_log': True, 'message': failed.error,
    }) + '\n', encoding='utf8')

    auth = LanAuthManager(lan=True)
    app = create_app(svc, lan=True, lan_ips=['192.168.1.10'], auth_manager=auth, owns_service=True)
    with TestClient(app, client=('192.168.1.50', 1234)) as client:
        base = '/api/devices/d1'
        assert client.get(f'{base}/history').status_code == 401
        assert client.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
        with svc._lock:
            svc._queues['d1'] = [failed]
            svc._record_completion_locked('d1', failed, notify=False)
            svc._record_completion_locked('d2', foreign, notify=False)
        provisional, = client.get(f'{base}/history').json()['items']
        assert provisional['id'] == 'same-first' and provisional['archived'] is True
        svc._drain_completions()
        old = load_queue_history(tmp_path)
        assert client.post(f'{base}/queue/clear', json={'only_finished': True}).json()['items'] == []
        with svc._lock:
            svc._record_completion_locked('d1', second, notify=False)
        svc._drain_completions()

        history = client.get(f'{base}/history').json()['items']
        assert [item['id'] for item in history] == ['same-second', 'same-first']
        saved = history[1]
        assert saved == provisional and saved['run_parameters'] == recorded and saved['completed'] == 1
        assert saved['confirmed_challenge'] == {'chapter': 28, 'difficulty_mode': 'hard'}
        assert load_queue_history(tmp_path)[-1] == old[-1]
        assert client.get(f'{base}/queue').json()['items'] == []
        assert len(client.get('/api/devices/d2/history').json()['items']) == 1
        assert client.get('/api/devices/missing/history').status_code == 404
        query = {'archive': 'true', 'run_id': run_id, 'task': '探索'}
        own_logs = client.get(f'{base}/logs', params=query).json()['entries']
        assert [entry['message'] for entry in own_logs] == [failed.error]
        assert client.get('/api/devices/d2/logs', params=query).json()['entries'] == []
        assert svc.pool.get('d1').status_snapshot()['state'] == 'idle'


def test_deferred_phone_preview_and_original_use_one_captured_frame(tmp_path, monkeypatch):
    from yys.console import worker as worker_module

    svc = ConsoleService(tmp_path, start_scheduler=False,
                         discovery_runner=lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout='fixture'))
    svc.add_device({'id': 'd1', 'serial': 'fake'})
    worker = svc.pool.get('d1')
    pixels = np.full((720, 1280, 3), (7, 46, 230), dtype=np.uint8)
    with worker._lock:
        worker._state = 'running'
        worker._active_app = SimpleNamespace(closed=False)
        worker._task_frame = (pixels, now_dt())

    encodes = []
    png = worker_module.encode_screenshot_png
    jpeg = worker_module.encode_screenshot_preview

    def encode_png(image):
        encodes.append('png')
        return png(image)

    def encode_jpeg(image):
        encodes.append('jpeg')
        return jpeg(image)

    monkeypatch.setattr(worker_module, 'encode_screenshot_png', encode_png)
    monkeypatch.setattr(worker_module, 'encode_screenshot_preview', encode_jpeg)
    path = '/api/devices/d1/screenshot'
    with TestClient(create_app(svc, owns_service=True)) as client:
        capture = client.post(f'{path}/capture?use_task_frame=true&defer_encode=true').json()
        assert capture['captured'] and 'size' not in capture
        assert encodes == []
        pixels.fill(0)

        preview = client.get(f'{path}?preview=true')
        assert preview.headers['content-type'] == 'image/jpeg'
        assert preview.headers['cache-control'] == 'no-store'
        assert preview.headers['x-captured-at'] == capture['captured_at']
        with Image.open(BytesIO(preview.content)) as image:
            assert image.size == (720, 405)
        assert client.get(f'{path}?preview=true').content == preview.content
        assert encodes == ['jpeg']

        original = client.get(path)
        assert original.headers['content-type'] == 'image/png'
        assert original.headers['x-captured-at'] == capture['captured_at']
        with Image.open(BytesIO(original.content)) as image:
            assert image.size == (1280, 720)
            assert image.getpixel((640, 360)) == (230, 46, 7)
        assert client.get(path).content == original.content
        assert encodes == ['jpeg', 'png']

        with worker._lock:
            worker._state = 'idle'
            worker._active_app = None
            worker._idle_capture_fn = lambda *_: original.content
        idle = client.post(f'{path}/capture?use_task_frame=true&defer_encode=true').json()
        assert idle['captured']
        assert client.get(path).content == original.content
        assert client.get(f'{path}?preview=true').headers['x-captured-at'] == idle['captured_at']
        assert encodes == ['jpeg', 'png', 'jpeg']


def test_compact_progress_clients_keep_structure_updates_and_skip_redundant_queues(tmp_path):
    svc = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *args, **kwargs: None)
    svc.add_device({'id': 'd1', 'serial': 'fake'})
    svc.enqueue('d1', task='solo', times=5)
    url = '/api/ws?device_id=d1&log_backlog=false'

    with TestClient(create_app(svc, owns_service=True)) as client:
        with client.websocket_connect(url) as legacy, client.websocket_connect(f'{url}&compact_progress=true') as compact:
            assert legacy.receive_json()['type'] == compact.receive_json()['type'] == 'snapshot'

            item = svc._pop_next_pending('d1')
            claim = legacy.receive_json()
            assert claim == compact.receive_json()
            assert claim['type'] == 'queue_updated' and claim['items'] == [item.to_dict()]
            svc._handle_item_updated('d1', item)
            svc._handle_item_updated('d1', item)

            item.completed, item.progress_target = 1, 5
            svc._handle_item_updated('d1', item, progress_in_state=True)
            # The running worker publishes this state after committing the active item's progress.
            state = {'type': 'device_state', 'device_id': 'd1', 'state': 'running', 'current_item': item.to_dict()}
            svc.broadcaster.publish(state)
            update = legacy.receive_json()
            assert update['type'] == 'queue_updated' and update['items'][0]['completed'] == 1
            assert legacy.receive_json() == compact.receive_json() == state

            # A cut-in task can report progress outside of the current worker item.
            item.completed = 2
            svc._handle_item_updated('d1', item)
            compact.send_text('ping')
            update = compact.receive_json()
            assert update['type'] == 'queue_updated' and update['items'][0]['completed'] == 2


def test_api_rest_websocket_history_and_static_spa(tmp_path):
    (tmp_path / 'config.toml').write_text(
        '[device]\nserial = "127.0.0.1:16384"\npackage = "com.netease.onmyoji"\n\n[guards]\nauto_login = false\n',
        encoding='utf-8',
    )

    # Seed a fake failure report & image under `.maaplus/runs/run123`
    run_dir = tmp_path / '.maaplus/runs/run123'
    fail_dir = run_dir / 'failures/step_01'
    fail_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / 'run.jsonl').write_text('{"event": "task.fail", "task": "solo", "reason": "boom"}\n', encoding='utf-8')
    (fail_dir / 'summary.md').write_text('# Failure\nboom', encoding='utf-8')
    (fail_dir / 'summary.json').write_text('{"reason": "boom"}', encoding='utf-8')
    (fail_dir / 'traceback.txt').write_text('Traceback...', encoding='utf-8')
    (fail_dir / 'snap.png').write_bytes(b'\x89PNG\r\n\x1a\nfakepng')
    (tmp_path / '.maaplus/secret.txt').write_text('secret', encoding='utf-8')

    # Seed static frontend dist
    dist_dir = tmp_path / 'dist'
    dist_dir.mkdir()
    (dist_dir / 'index.html').write_text('<!doctype html><div id="root">console</div>', encoding='utf-8')

    adb_out = 'List of devices attached\nemulator-5554 device\n127.0.0.1:16384 device\n'

    def fake_runner(cmd, **kwargs):
        if cmd[1] == 'devices':
            return SimpleNamespace(returncode=0, stdout=adb_out)
        return SimpleNamespace(returncode=0, stdout='MUMU_HW_1\n')

    svc = ConsoleService(
        workspace_dir=tmp_path,
        start_scheduler=False,
        discovery_runner=fake_runner,
    )
    app = create_app(service=svc, dist_dir=dist_dir, owns_service=True)

    with TestClient(app) as client:
        # Static SPA & missing /api route
        home = client.get('/')
        assert home.status_code == 200
        assert 'console' in home.text
        assert client.get('/api/missing').status_code == 404

        # Health & discovery
        assert client.get('/api/health').json()['status'] == 'ok'
        groups = client.post('/api/devices/discover', json={}).json()['groups']
        assert len(groups) == 1
        assert set(groups[0]['addresses']) == {'127.0.0.1:16384', 'emulator-5554'}

        # Device CRUD + queue + preset
        dev = client.post('/api/devices', json={'name': 'Main', 'serial': '127.0.0.1:16384'}).json()
        dev_id = dev['id']
        client.post(f'/api/devices/{dev_id}/queue', json={'task': 'solo', 'times': 3}).raise_for_status()
        q = client.get(f'/api/devices/{dev_id}/queue').json()['items']
        assert len(q) == 1 and q[0]['task'] == 'solo'

        # Config validation + safety warning gate
        cfg_view = client.get('/api/config', params={'device_id': dev_id}).json()
        assert cfg_view['settings']['guards']['auto_login'] is False

        risky_res = client.post('/api/config', json={
            'device_id': dev_id,
            'patch': {'guards': {'auto_login': True}},
            'confirmed': False,
        }).json()
        assert risky_res['requires_confirmation'] is True
        assert risky_res['saved'] is False

        ok_res = client.post('/api/config', json={
            'device_id': dev_id,
            'patch': {'guards': {'auto_login': True}},
            'confirmed': True,
        }).json()
        assert ok_res['saved'] is True
        assert Path(ok_res['backup_path']).is_file()

        # Indexed history is available for feedback and paginated API clients.
        assert any(item['run_id'] == 'run123' for item in svc.list_history())
        assert any(item['run_id'] == 'run123' for item in client.get('/api/history').json()['items'])

        # Logs query & download + WebSocket live stream
        svc.log_store.append(dev_id, level='INFO', task='单人御魂', message='hello-ws-log')
        assert 'hello-ws-log' in client.get(f'/api/devices/{dev_id}/logs/download').text

        with client.websocket_connect(f'/api/ws?device_id={dev_id}') as ws:
            snap_msg = ws.receive_json()
            assert snap_msg['type'] == 'snapshot'
            backlog_msg = ws.receive_json()
            assert backlog_msg['type'] == 'log_backlog'
            assert any(e['message'] == 'hello-ws-log' for e in backlog_msg['entries'])

            svc.log_store.append(dev_id, level='WARNING', task='单人御魂', message='live-log-event', run_id='new-run')
            live_msg = ws.receive_json()
            assert live_msg['type'] == 'log'
            assert live_msg['entry']['message'] == 'live-log-event'
            assert live_msg['entry']['run_id'] == 'new-run'

            ws.send_text('ping')
            pong_msg = ws.receive_json()
            assert pong_msg['type'] == 'pong'

        svc.log_store.append(dev_id, level='ERROR', task='领取邮箱', message='other-task-error')
        svc.log_store.append(dev_id, level='CRITICAL', task='单人御魂', message='critical-log-event', run_id='old-run')
        filters = {'task': '单人御魂', 'level': 'WARNING,ERROR,CRITICAL'}
        entries = client.get(f'/api/devices/{dev_id}/logs', params=filters).json()['entries']
        assert [e['message'] for e in entries] == ['live-log-event', 'critical-log-event']
        exported = client.get(f'/api/devices/{dev_id}/logs/download', params=filters).text
        assert 'live-log-event' in exported and 'critical-log-event' in exported
        assert 'hello-ws-log' not in exported and 'other-task-error' not in exported
        scoped = {**filters, 'run_id': 'new-run'}
        entries = client.get(f'/api/devices/{dev_id}/logs', params=scoped).json()['entries']
        assert [e['message'] for e in entries] == ['live-log-event']
        exported = client.get(f'/api/devices/{dev_id}/logs/download', params=scoped).text
        assert 'live-log-event' in exported and 'critical-log-event' not in exported

        with client.websocket_connect(f'/api/ws?device_id={dev_id}&log_backlog=false') as ws:
            assert ws.receive_json()['type'] == 'snapshot'
            ws.send_text('ping')
            assert ws.receive_json()['type'] == 'pong'
            assert client.delete(f'/api/devices/{dev_id}/logs').json() == {'ok': True}
            assert ws.receive_json() == {'type': 'log_backlog', 'device_id': dev_id,
                                         'entries': [], 'replace': True}
            receipt = svc.log_store.append(dev_id, message='after-clear')
            assert ws.receive_json() == {'type': 'log', 'device_id': dev_id, 'entry': receipt}
            assert client.get(f'/api/devices/{dev_id}/logs').json() == {'entries': [receipt]}


def test_built_frontend_served_by_fastapi(tmp_path):
    built_index = Path(__file__).resolve().parents[1] / 'console/web/dist/index.html'
    assert built_index.is_file()
    svc = ConsoleService(workspace_dir=tmp_path, start_scheduler=False)
    app = create_app(service=svc, owns_service=True)
    with TestClient(app) as client:
        resp = client.get('/')
        assert resp.status_code == 200
        assert resp.content == built_index.read_bytes()
