"""One-click feedback: one zip with what a developer needs, built locally, nothing sent."""
from datetime import datetime, timezone
from pathlib import Path
import zipfile

import pytest

from yys.console.feedback import FEEDBACK_EMAIL, build_feedback, resolve_feedback_file
from yys.console.models import write_json
from yys.console.service import ConsoleService

RUN = 'a' * 32
NOW = datetime(2026, 11, 15, 17, 5, 9, tzinfo=timezone.utc)


@pytest.fixture
def service(tmp_path):
    write_json(tmp_path / '.maaplus/console/devices.json', {
        'devices': [{'id': 'dev1', 'name': 'Dev 1', 'serial': '127.0.0.1:16384', 'config_file': 'config.toml'}],
    })
    (tmp_path / 'config.toml').write_text('[device]\nserial = "127.0.0.1:16384"\n', encoding='utf-8')
    write_json(tmp_path / '.maaplus/console/history.json', {'items': [{
        'id': 'q1', 'task': 'daily', 'task_name': '一键每日', 'status': 'failed', 'error': 'boom',
        'run_id': RUN, 'device_id': 'dev1', 'device_name': 'Dev 1',
        'started_at': '2026-11-15T17:01:34+07:00', 'finished_at': '2026-11-15T17:02:21+07:00',
    }]})
    run = tmp_path / '.maaplus/runs' / RUN
    failure = run / 'failures/20261115T100216Z-每日一签'
    (failure / 'images').mkdir(parents=True)
    (run / 'run.jsonl').write_text('{"event": "task.failed"}\n', encoding='utf-8')
    (failure / 'summary.md').write_text('summary', encoding='utf-8')
    (failure / 'images/last.png').write_bytes(b'png')
    (run / 'images').mkdir()
    (run / 'images/unrelated.png').write_bytes(b'x' * 10)
    svc = ConsoleService(workspace_dir=tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    yield svc
    svc.close()


def test_bundle_holds_log_run_failure_config_and_description(service, tmp_path):
    service.log_store.append('dev1', task='每日一签', message='点击「庭院事务」（100, 200）')
    result = build_feedback(service, 'dev1', '卡在庭院', now=NOW)

    assert result['filename'] == 'yys-feedback-20261115-170509.zip'
    assert result['email'] == FEEDBACK_EMAIL and result['runs'] == [RUN]
    assert '一键每日' in result['subject'] and result['filename'] in result['body'] and '卡在庭院' in result['body']
    path = Path(result['path'])
    assert path.parent == tmp_path / '.maaplus/feedback'
    with zipfile.ZipFile(path) as bundle:
        names = set(bundle.namelist())
        assert {'说明.txt', 'console-log.txt', 'config/config.toml', 'console/history.json',
                f'runs/{RUN}/run.jsonl', f'runs/{RUN}/failures/20261115T100216Z-每日一签/summary.md',
                f'runs/{RUN}/failures/20261115T100216Z-每日一签/images/last.png'} <= names
        assert not any('unrelated' in name or 'devices.json' in name for name in names)
        assert '点击「庭院事务」' in bundle.read('console-log.txt').decode('utf-8')
        report = bundle.read('说明.txt').decode('utf-8')
        assert '卡在庭院' in report and '127.0.0.1:16384' in report and 'python:' in report


def test_download_only_serves_generated_bundles(service, tmp_path):
    result = build_feedback(service, 'dev1', now=NOW)
    assert resolve_feedback_file(tmp_path, result['filename']) == Path(result['path'])
    for bad in ('../console/devices.json', 'yys-feedback-20261115-170509.zip/../x', 'other.zip', ''):
        with pytest.raises(KeyError):
            resolve_feedback_file(tmp_path, bad)


def test_http_round_trip_and_unknown_device(service):
    from fastapi.testclient import TestClient
    from yys.console.api import create_app
    with TestClient(create_app(service), base_url='http://127.0.0.1') as client:
        created = client.post('/api/devices/dev1/feedback', json={'description': '测试'})
        assert created.status_code == 200, created.text
        body = created.json()
        fetched = client.get(body['download_url'])
        assert fetched.status_code == 200 and fetched.content[:2] == b'PK'
        assert client.post('/api/devices/nope/feedback', json={}).status_code == 404
        assert client.get('/api/feedback/nope.zip').status_code == 404
