from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.service import ConsoleService


def _client(tmp_path: Path):
    service = ConsoleService(tmp_path, start_scheduler=False)
    return service, TestClient(create_app(service))


def test_ui_config_defaults_and_persistence(tmp_path: Path) -> None:
    service, client = _client(tmp_path)
    try:
        with client:
            resp = client.get('/api/ui-config')
            assert resp.status_code == 200
            data = resp.json()
            assert data['guide_enabled'] is True
            assert data['tips_enabled'] is True
            assert [item['task_key'] for item in data['quick_actions']] == [
                'daily',
                'exploration',
                'personal',
                'foster',
                'awakening',
                'liudao',
            ]
            assert data['guide_try_task']['task_key'] == 'mail'
            assert data['guide_try_task']['default_count'] == 1
            assert data['guide_try_secondary']['task_key'] == 'awakening'

            updated = {
                'guide_enabled': False,
                'tips_enabled': False,
                'quick_actions': [
                    {'task_key': 'awakening', 'label': '刷觉醒', 'default_count': 15},
                    {'task_key': 'foster', 'label': '好友寄养', 'default_count': 1},
                ],
                'guide_try_task': {'task_key': 'exploration', 'label': '探一把', 'default_count': 2},
                'guide_try_secondary': None,
                'guide_steps': [{'id': 'welcome', 'title': '你好', 'description': '自定义说明'}],
                'tips': [{'id': 'quick_actions', 'title': '快捷提示', 'body': '点一下就能跑'}],
            }
            put_resp = client.put('/api/ui-config', json=updated)
            assert put_resp.status_code == 200
            assert put_resp.json() == updated

            persisted = tmp_path / '.maaplus/console/ui.json'
            assert persisted.is_file()
            assert json.loads(persisted.read_text(encoding='utf-8')) == updated
    finally:
        service.close()

    # Reload via a fresh service instance on the same workspace.
    reloaded_service, reloaded_client = _client(tmp_path)
    try:
        with reloaded_client:
            again = reloaded_client.get('/api/ui-config')
            assert again.status_code == 200
            assert again.json()['guide_enabled'] is False
            assert again.json()['quick_actions'][0]['default_count'] == 15
    finally:
        reloaded_service.close()


def test_ui_config_rejects_invalid_payloads(tmp_path: Path) -> None:
    service, client = _client(tmp_path)
    try:
        with client:
            bad_payloads = [
                [],
                {'unknown_key': True},
                {'guide_enabled': 'yes'},
                {'tips_enabled': 1},
                {'quick_actions': 'not-a-list'},
                {'quick_actions': [{'task_key': 'nonexistent_task', 'label': 'Bad', 'default_count': 1}]},
                {'quick_actions': [{'task_key': 'exploration', 'label': 'Zero', 'default_count': 0}]},
                {'quick_actions': [{'task_key': 'exploration', 'label': 'Neg', 'default_count': -3}]},
                {'quick_actions': [{'task_key': 'exploration', 'label': 'Bool', 'default_count': True}]},
                {'quick_actions': [{'task_key': 'exploration', 'label': 'Float', 'default_count': 1.5}]},
                {'quick_actions': [{'task_key': 'exploration', 'label': '   ', 'default_count': 1}]},
                {'quick_actions': [{'task_key': 'daily', 'label': 'Routine>1', 'default_count': 3}]},
                {'quick_actions': [{'task_key': 'foster', 'label': 'Foster>1', 'default_count': 2}]},
                {'guide_try_task': {'task_key': 'unknown', 'label': 'X', 'default_count': 1}},
                {'guide_steps': [{'id': 'welcome', 'title': 'Hi'}, {'id': 'welcome', 'title': 'Dup'}]},
                {'quick_actions': [{'task_key': 'daily', 'options': {'auto_summon': True}}]},
                {'guide_try_task': {'task_key': 'mail', 'options': {'enabled': True}}},
                {'guide_try_secondary': {'task_key': 'awakening', 'default_count': '2'}},
                {'quick_actions': [{'task_key': 'exploration', 'default_count': 10000}]},
                {'quick_actions': [{'task_key': 'exploration', 'default_count': None}]},
            ]
            for payload in bad_payloads:
                resp = client.put('/api/ui-config', json=payload)
                assert resp.status_code == 400, f'Expected 400 for {payload!r}, got {resp.status_code}'
    finally:
        service.close()


def test_create_config_from_example_safe_and_never_overwrites(tmp_path: Path) -> None:
    example_file = tmp_path / 'config.example.toml'
    example_file.write_text('[device]\nserial = "127.0.0.1:16384"\n', encoding='utf-8')

    service, client = _client(tmp_path)
    try:
        with client:
            resp = client.post('/api/config/from-example', json={})
            assert resp.status_code == 200
            body = resp.json()
            assert body['created'] is True
            assert body['already_exists'] is False

            target = tmp_path / 'config.toml'
            assert target.is_file()
            assert '127.0.0.1:16384' in target.read_text(encoding='utf-8')

            # Existing config.toml must NEVER be overwritten.
            custom_text = '[device]\nserial = "custom:5555"\n'
            target.write_text(custom_text, encoding='utf-8')
            second = client.post('/api/config/from-example', json={'config_file': 'config.toml'})
            assert second.status_code == 200
            second_body = second.json()
            assert second_body['created'] is False
            assert second_body['already_exists'] is True
            assert target.read_text(encoding='utf-8') == custom_text

            # Reject path traversal and non-toml paths.
            for bad_name in ('../escape.toml', 'notes.txt', 'dir:name.toml'):
                bad = client.post('/api/config/from-example', json={'config_file': bad_name})
                assert bad.status_code == 400
    finally:
        service.close()
