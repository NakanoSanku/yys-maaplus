from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from threading import Lock

from fastapi.testclient import TestClient
import pytest

from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.health_monitor import process_sample


@pytest.mark.soak
def test_virtual_week_keeps_console_resources_bounded(tmp_path, monkeypatch):
    for profile in ('main', 'alt'):
        (tmp_path / f'{profile}.toml').write_text('schema_version = 1\n', encoding='utf-8')
    monkeypatch.setattr('yys.console.service.resolve_device_identity', lambda serial, *_a, **_kw: serial)
    days, iterations = 7, 10_000
    epoch = datetime(2026, 12, 7, 6, tzinfo=timezone.utc)
    elapsed = timedelta()
    clock_lock = Lock()

    def clock():
        with clock_lock:
            return epoch + elapsed

    def advance(seconds):
        nonlocal elapsed
        with clock_lock:
            elapsed += timedelta(seconds=seconds)
            return epoch + elapsed

    service = ConsoleService(tmp_path, start_scheduler=False, clock=clock)
    ids = [f'device-{index}' for index in range(4)]
    marks = [process_sample()]

    def settle(device_id, item, when):
        service._handle_item_finished(device_id, replace(
            item, status='done', completed=1, result={'status': 'done'},
            started_at=(when - timedelta(seconds=1)).isoformat(), finished_at=when.isoformat(),
        ))

    def run(device_id):
        for index in range(iterations // len(ids)):
            when = advance(days * 86400 / iterations)
            service.enqueue(device_id, task='mail', account_id='main' if index % 2 else 'alt', front=index % 17 == 0)
            item = service._pop_next_pending(device_id)
            assert item is not None
            settle(device_id, item, when)
            if index % 125 == 0:
                service.log_store.append(device_id, message='离线完成')

    try:
        for device_id in ids:
            accounts = {profile: {'channel': '测试', 'login_id': f'{device_id}-{profile}', 'server': '离线区',
                                  'role': profile, 'config_file': f'{profile}.toml'} for profile in ('main', 'alt')}
            service.add_device({'id': device_id, 'serial': device_id, 'accounts': accounts, 'confirm_account_switch': True})
        service.upsert_schedule({'id': 'virtual', 'name': '离线触发', 'device_id': ids[0], 'target_key': 'mail',
                                 'kind': 'once', 'run_at': (clock() + timedelta(seconds=20)).isoformat(),
                                 'account_id': 'alt', 'auto_start': False})
        with TestClient(create_app(service)) as client, ThreadPoolExecutor(max_workers=4) as workers:
            pending = [workers.submit(run, device_id) for device_id in ids]
            advance(30)
            assert service.scheduler.tick() == ['virtual']
            for index in range(12):
                with client.websocket_connect(f'/api/ws?device_id={ids[index % 4]}&log_backlog=false') as socket:
                    assert socket.receive_json()['type'] == 'snapshot'
                if index % 3 == 0:
                    service.save_config(config_file='main.toml', raw_toml=f'# 第 {index} 次热保存\nschema_version = 1\n')
                    assert service.export_backup()[0]
                    marks.append(service.health.sample(maintain=True))
            for task in pending:
                task.result(timeout=900)
        tail = service._pop_next_pending(ids[0])
        assert tail is not None
        settle(ids[0], tail, clock())
        assert service._pop_next_pending(ids[0]) is None
        marks.append(service.health.sample(maintain=True))
        with closing(sqlite3.connect(service.health.database)) as database:
            assert database.execute("SELECT COUNT(*) FROM records WHERE source='queue'").fetchone() == (iterations + 1,)
        assert not service._history_errors and not service._completions
        assert all(len(service.get_queue(device_id)) <= 20 for device_id in ids)
    finally:
        service.close()

    marks.append(process_sample())
    (tmp_path / 'soak-resources.json').write_text(json.dumps(marks, indent=2), encoding='utf-8')
    initial, final = marks[0], marks[-1]
    assert final['threads'] <= initial['threads'] + 4
    if initial['handles'] is not None and final['handles'] is not None:
        assert final['handles'] <= initial['handles'] + 40
    if initial['rss_bytes'] is not None:
        peak = max(sample['rss_bytes'] for sample in marks if sample['rss_bytes'] is not None)
        assert peak <= initial['rss_bytes'] + 160 * 1024**2
