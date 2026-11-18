"""One-click feedback: one zip with what a developer needs, built locally, nothing sent."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
from threading import Barrier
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
    from yys.console.history import append_queue_history
    append_queue_history(tmp_path, {'id': 'q2', 'task': 'illustration', 'task_name': '插画',
                         'device_id': 'dev1', 'status': 'done',
                         'result': {'status': 'skipped', 'reason': 'no illustration reward overlay'}})
    service.log_store.append('dev1', task='每日一签', message='点击「庭院事务」（100, 200）')
    result = build_feedback(service, 'dev1', '卡在庭院', now=NOW)

    assert re.fullmatch(r'yys-feedback-20261115-170509-[0-9a-f]{32}\.zip', result['filename'])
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
        assert 'no illustration reward overlay' in report


def test_failure_evidence_remains_next_to_its_screenshot_in_feedback(service, tmp_path):
    failure = Path('failures/20261115T100216Z-每日一签')
    run = tmp_path / '.maaplus/runs' / RUN
    (run / failure / 'evidence.jsonl').write_text('{"debug_path":"images/last.png"}\n', encoding='utf-8')
    bundle_path = build_feedback(service, 'dev1', now=NOW)['path']
    with zipfile.ZipFile(bundle_path) as bundle:
        directory = f'runs/{RUN}/{failure.as_posix()}'
        record = json.loads(bundle.read(f'{directory}/evidence.jsonl'))
        assert bundle.read(f"{directory}/{record['debug_path']}") == b'png'


def test_oversized_legacy_trace_keeps_a_bounded_step_summary(service, tmp_path, monkeypatch):
    from yys.console import feedback, history

    monkeypatch.setattr(feedback, 'MAX_TRACE_BYTES', 1024)
    monkeypatch.setattr(history, 'MAX_EVENT_BYTES', 1024)
    monkeypatch.setattr(feedback, 'MAX_STEPS_BYTES', 280)
    trace = tmp_path / '.maaplus/runs' / RUN / 'run.jsonl'
    fields = {'ts': NOW.isoformat(), 'task': '寮突'}
    rows = [
        {'event': 'maa.notification', 'details': 'x' * 4096},
        *[{'event': 'logic.step', **fields, 'message': f'检查第 {index} 个对手'} for index in range(20)],
        {'event': 'task.failed', **fields, 'error': '结算超时'},
    ]
    trace.write_text('\n'.join(json.dumps(row, ensure_ascii=False) for row in rows), encoding='utf-8')
    parsed = history._parse_run_jsonl_uncached(trace)
    assert (parsed['task'], parsed['outcome'], parsed['reason']) == ('寮突', 'failed', '结算超时')
    with zipfile.ZipFile(build_feedback(service, 'dev1', now=NOW)['path']) as bundle:
        assert f'runs/{RUN}/run.jsonl' not in bundle.namelist()
        summary = bundle.read(f'runs/{RUN}/steps.txt')
        assert len(summary) <= feedback.MAX_STEPS_BYTES
        text = summary.decode('utf-8')
        assert '已省略' in text and '检查第 0 个对手' not in text and '检查第 19 个对手' in text
        assert text.rstrip().endswith(f'{NOW.isoformat()} ERROR   [寮突] 失败 · 结算超时')


def test_verbose_feedback_prioritizes_key_records_over_the_raw_projection(tmp_path):
    from yys.console.feedback import steps_from_trace

    trace = tmp_path / 'verbose.jsonl'
    fields = dict(timestamp=NOW.isoformat(), task='寮突')
    rows = [{'event': 'task.tick', **fields, 'result': 'CONTINUE'},
            {'event': 'task.started', **fields, 'key_log': True, 'level': 'INFO', 'message': '开始任务'},
            {'event': 'task.tick', **fields, 'result': 'DONE'},
            {'event': 'task.done', **fields, 'key_log': True, 'level': 'INFO', 'message': '完成 6/6 胜'}]
    trace.write_text('\n'.join(json.dumps(row) for row in rows), encoding='utf-8')
    assert [line.split('[寮突] ')[1] for line in steps_from_trace(trace).splitlines()] == ['开始任务', '完成 6/6 胜']


def test_download_only_serves_generated_bundles(service, tmp_path):
    result = build_feedback(service, 'dev1', now=NOW)
    assert resolve_feedback_file(tmp_path, result['filename']) == Path(result['path'])
    legacy = Path(result['path']).with_name('yys-feedback-20261115-170509.zip')
    legacy.write_bytes(b'previous bundle')
    assert resolve_feedback_file(tmp_path, legacy.name).read_bytes() == b'previous bundle'
    for bad in ('../console/devices.json', 'yys-feedback-20261115-170509.zip/../x', 'other.zip',
                result['filename'].replace('.zip', '.part'), result['filename'] + '\n', ''):
        with pytest.raises(KeyError):
            resolve_feedback_file(tmp_path, bad)


def test_simultaneous_feedback_downloads_belong_to_their_devices(service, tmp_path, monkeypatch):
    service.add_device({'id': 'dev2', 'name': 'Dev 2', 'serial': 'fake:2', 'identity': 'offline2'})
    ready = Barrier(2)
    folder = tmp_path / '.maaplus/feedback'
    def export(device_id):
        assert not list(folder.glob('*.zip'))
        ready.wait(timeout=5)
        return f'log from {device_id}'
    monkeypatch.setattr(service.log_store, 'export_text', export)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda device: build_feedback(service, device, now=NOW), ('dev1', 'dev2')))
    assert results[0]['download_url'] != results[1]['download_url']
    for device, result in zip(('dev1', 'dev2'), results):
        filename = result['download_url'].rsplit('/', 1)[1]
        with zipfile.ZipFile(resolve_feedback_file(tmp_path, filename)) as bundle:
            assert bundle.read('console-log.txt').decode() == f'log from {device}'
    assert not list(folder.glob('*.part'))


def test_failed_feedback_leaves_no_partial_archive(service, tmp_path, monkeypatch):
    def broken(_):
        raise OSError('log unavailable')
    monkeypatch.setattr(service.log_store, 'export_text', broken)
    with pytest.raises(OSError, match='log unavailable'):
        build_feedback(service, 'dev1', now=NOW)
    assert not list((tmp_path / '.maaplus/feedback').iterdir())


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
