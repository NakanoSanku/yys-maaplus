from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.history import append_queue_history
from yys.console.service import ConsoleService
from yys.telemetry import CHINA


def test_daily_board_catch_up_uses_done_receipts_and_beijing_reset(tmp_path):
    now = datetime(2026, 12, 10, 5, 59, tzinfo=CHINA)
    service = ConsoleService(tmp_path, clock=lambda: now, start_scheduler=False)
    service.add_device({'id': 'daily', 'serial': 'offline-daily'})
    for key, status, stamp in (
        ('mail', 'done', '2026-12-09T07:00:00+08:00'),
        ('shop', 'failed', '2026-12-09T07:30:00+08:00'),
        ('agency', 'done', '2026-12-09T05:59:00+08:00'),
    ):
        append_queue_history(tmp_path, {'id': 'old-' + key, 'task': key, 'device_id': 'daily',
                                       'status': status, 'finished_at': stamp})
    with TestClient(create_app(service, owns_service=True)) as client:
        url = '/api/stats/daily-goals?device_id=daily'
        tasks = ['mail', 'shop', 'agency', 'demon_encounter', 'kirin', 'yinjie']
        report = client.put(url, json={'tasks': tasks}).json()
        assert report['day'] == '2026-12-09'
        assert {row['task']: row['state'] for row in report['goals']} == {
            'mail': 'done', 'shop': 'open', 'agency': 'open', 'demon_encounter': 'closed', 'kirin': 'closed',
        }
        url_catch = '/api/devices/daily/queue/catch-up'
        with ThreadPoolExecutor(max_workers=2) as jobs:
            added = list(jobs.map(lambda _: client.post(url_catch).json()['added'], range(2)))
        assert sorted(added) == [0, 2]
        assert [row['task'] for row in service.get_queue('daily')] == ['shop', 'agency']
        now = now.replace(hour=6, minute=0)
        new = client.get(url).json()
        assert new['day'] == '2026-12-10'
        assert {row['task']: row['state'] for row in new['goals']}['mail'] == 'open'
        kirin = next(row for row in new['goals'] if row['task'] == 'kirin')
        assert (kirin['state'], kirin['opens_at'], kirin['closes_at']) == (
            'open', '2026-12-10T06:00:00+08:00', '2026-12-10T23:00:00+08:00',
        )
        assert client.put(url, json={'tasks': ['account_switch']}).status_code == 400


def test_room_window_work_and_custom_selection_are_account_scoped(tmp_path):
    now = datetime(2026, 12, 11, 19, 5, tzinfo=CHINA)
    service = ConsoleService(tmp_path, clock=lambda: now, start_scheduler=False)
    accounts = {key: {'name': key, 'login_id': key, 'role': key, 'channel': 'official', 'server': 'offline',
                      'config_file': 'config-' + key + '.toml'}
                for key in ('one', 'two')}
    for row in accounts.values():
        (tmp_path / row['config_file']).write_text('schema_version = 1\n', encoding='utf-8')
    service.add_device({'id': 'daily', 'serial': 'offline-account-goals', 'accounts': accounts,
                        'confirm_account_switch': True})
    append_queue_history(tmp_path, {'id': 'a', 'device_id': 'daily', 'account_id': 'one',
                                   'status': 'done', 'finished_at': '2026-12-11T19:01:00+08:00', 'task': 'mail'})
    with TestClient(create_app(service, owns_service=True)) as client:
        url = '/api/stats/daily-goals?device_id=daily&account_id='
        assert client.put(url + 'one', json={'tasks': ['mail']}).is_success
        assert client.put(url + 'two', json={'tasks': ['mail', 'kirin', 'yinjie']}).is_success
        assert client.get(url + 'one').json()['goals'][0]['state'] == 'done'
        assert {row['task']: row['state'] for row in client.get(url + 'two').json()['goals']} == {
            'mail': 'open', 'yinjie': 'open',
        }
        response = client.post('/api/devices/daily/queue/catch-up?account_id=two')
        assert response.json()['added'] == 2
        assert all(row['account_id'] == 'two' for row in service.get_queue('daily'))
