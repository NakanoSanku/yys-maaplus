"""Retired tasks and options still load from old data."""
from __future__ import annotations

import pytest

from yys.console.models import read_json, write_json
from yys.console.service import ConsoleService
from yys.settings import parse_toml
from yys.tasks import ALL_TASKS, find_task

REMOVED = ('daily', 'scroll', 'signin', 'courtyard_bonus', 'golden', 'event_phase2', 'illustration')


def service(tmp_path):
    return ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)


@pytest.mark.parametrize('key', (*REMOVED, '插画'))
def test_the_task_is_gone_from_the_catalog(key):
    assert key not in {spec.key for spec in ALL_TASKS}
    with pytest.raises(ValueError, match='未知任务'):
        find_task(key)


def test_old_config_sections_are_ignored():
    text = '\n'.join(f'[{key}]\ntimes = 3' if key == 'scroll' else f'[{key}]\nmode = "inspect"' for key in REMOVED)
    settings = parse_toml(text + '\nconfirm_enable = true\n[mail]\nconfirm_wait_seconds = 5\n', source='old.toml')
    assert settings.mail.confirm_wait_seconds == 5
    assert not any(hasattr(settings, key) for key in REMOVED)
    assert 'illustration.confirm_enable' not in settings.explicit_keys
    with pytest.raises(ValueError, match='未知配置节'):
        parse_toml('[made_up]\nx = 1\n', source='bad.toml')


def test_saved_queues_presets_and_schedules_drop_removed_tasks(tmp_path):
    console = tmp_path / '.maaplus/console'
    write_json(console / 'devices.json', {'devices': [{'id': 'd1', 'name': 'D1', 'serial': 'fake'}]})
    write_json(console / 'queues.json', {
        'queues': {'d1': [
            {'id': 'q1', 'task': 'signin', 'task_name': '每日一签', 'status': 'pending'},
            {'id': 'q2', 'task': 'mail', 'task_name': '领取邮箱', 'status': 'pending'},
            {'id': 'q3', 'task': 'golden', 'task_name': '金币', 'status': 'done'},
            {'id': 'q4', 'task': 'illustration', 'task_name': '插画', 'status': 'pending'},
        ]},
        'presets': [
            {'id': 'plan-daily', 'name': '一键日常', 'items': [{'task': 'mail'}]},
            {'id': 'plan-scroll', 'name': '一键绘卷', 'items': [{'task': 'exploration'}]},
            {'id': 'mine', 'name': '早上', 'items': [
                {'task': 'signin'}, {'task': 'mail'}, {'task': 'golden'}, {'task': 'illustration'},
            ]},
            {'id': 'gone', 'name': '只签到', 'items': [{'task': 'signin'}]},
        ],
        'plans_seeded': True,
    })
    write_json(console / 'schedules.json', {'rules': [
        {'id': 'r-old', 'name': '签到', 'device_id': 'd1', 'kind': 'daily', 'time_hhmm': '08:00',
         'target_type': 'task', 'target_key': 'signin', 'enabled': True},
        {'id': 'r-ok', 'name': '邮箱', 'device_id': 'd1', 'kind': 'daily', 'time_hhmm': '09:00',
         'target_type': 'task', 'target_key': 'mail', 'enabled': True},
        {'id': 'r-illustration', 'name': '插画', 'device_id': 'd1', 'kind': 'daily', 'time_hhmm': '08:00',
         'target_type': 'task', 'target_key': 'illustration', 'enabled': True},
    ]})
    svc = service(tmp_path)
    try:
        assert [q['task'] for q in svc.get_queue('d1')] == ['mail']
        assert svc.get_queue('d1')[0]['task_name'] == '一键领取邮箱奖励'
        assert {p['id']: [i['task'] for i in p['items']] for p in svc.list_presets() if p['id'] != 'daily-collection'} == {'mine': ['mail']}
        assert [r['id'] for r in svc.list_schedules()['rules']] == ['r-ok']
        assert all(row['key'] not in REMOVED for row in svc.list_tasks())
    finally:
        svc.close()
    saved = read_json(console / 'queues.json', {})
    assert [q['task'] for q in saved['queues']['d1']] == ['mail']
    assert 'plans_seeded' not in saved
    assert [r['id'] for r in read_json(console / 'schedules.json', {})['rules']] == ['r-ok']


def test_a_fresh_console_seeds_the_supported_player_profiles(tmp_path):
    svc = service(tmp_path)
    try:
        from yys.profiles import profiles
        seeded = svc.list_presets()
        assert {row['id'] for row in seeded} == {p['plan']['id'] for p in profiles()} | {'daily-collection'}
        assert all(item['task'] not in REMOVED for row in seeded for item in row['items'])
    finally:
        svc.close()


# --- 「仅核对」/「仅预览」 run modes were removed; old profiles and saved options still load. ---

def test_old_inspect_and_preview_fields_are_ignored():
    text = '\n'.join([
        '[mail]\nmode = "inspect"', '[foster]\nmode = "preview"\nmax_pages = 3',
        '[bond]\nmode = "inspect"\ninspection_exit = "stay"', '[dojo]\nmode = "inspect"\ninspection_exit = "overview"',
        '[monthly]\nmode = "preview"\ngenji_boss = 2', '[qiling]\ntarget_policy = "inspect"',
        '[bounty]\nmode = "claim_only"',
    ])
    settings = parse_toml(text, source='old.toml')
    assert not hasattr(settings.mail, 'mode') and not hasattr(settings.bond, 'inspection_exit')
    assert settings.foster.max_pages == 3
    assert settings.qiling.target_policy == 'search'
    assert settings.bounty.mode == 'claim_only'  # a real run mode, kept
    assert 'mail.mode' not in settings.explicit_keys


def test_saved_retired_options_are_stripped_on_load(tmp_path):
    console = tmp_path / '.maaplus/console'
    write_json(console / 'devices.json', {'devices': [{'id': 'd1', 'name': 'D1', 'serial': 'fake'}]})
    write_json(console / 'queues.json', {
        'queues': {'d1': [
            {'id': 'q1', 'task': 'foster', 'task_name': '寄养', 'status': 'pending',
             'options': {'mode': 'preview', 'max_pages': 2}},
            {'id': 'q2', 'task': 'qiling', 'task_name': '契灵', 'status': 'pending',
             'options': {'target_policy': 'inspect'}},
            {'id': 'q3', 'task': 'shop', 'task_name': '领取每日免费礼包', 'status': 'pending',
             'options': {'end_location': 'gift'}},
        ]},
        'presets': [{'id': 'p1', 'name': '核对', 'items': [
            {'task': 'dojo', 'options': {'mode': 'inspect', 'inspection_exit': 'overview'}},
            {'task': 'shop', 'options': {'end_location': 'gift'}},
        ]}],
    })
    write_json(console / 'schedules.json', {'rules': [
        {'id': 'r1', 'name': '月活', 'device_id': 'd1', 'kind': 'daily', 'time_hhmm': '09:00',
         'target_type': 'task', 'target_key': 'monthly', 'enabled': True,
         'options': {'mode': 'preview', 'page_title': '梦境回廊'}},
        {'id': 'r2', 'name': '悬赏', 'device_id': 'd1', 'kind': 'daily', 'time_hhmm': '10:00',
         'target_type': 'task', 'target_key': 'bounty', 'enabled': True, 'options': {'mode': 'claim_only'}},
        {'id': 'r3', 'name': '免费礼包', 'device_id': 'd1', 'kind': 'daily', 'time_hhmm': '09:00',
         'target_type': 'task', 'target_key': 'shop', 'enabled': True, 'options': {'end_location': 'gift'}},
    ]})
    svc = service(tmp_path)
    try:
        assert [q['options'] for q in svc.get_queue('d1')] == [{'max_pages': 2}, {}, {}]
        assert [item['options'] for item in svc.list_presets()[0]['items']] == [{}, {}]
        rules = {r['id']: r for r in svc.list_schedules()['rules']}
        assert rules['r1']['options'] == {'page_title': '梦境回廊'}
        assert rules['r2']['options'] == {'mode': 'claim_only'}
        assert rules['r3']['options'] == {}
        shop = next(task for task in svc.list_tasks() if task['key'] == 'shop')
        assert 'challenge_options' not in shop
    finally:
        svc.close()
