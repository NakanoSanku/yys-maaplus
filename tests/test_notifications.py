"""Terminal outcomes and provider contracts are tested with an offline transport."""
import hashlib
import json
from threading import Event

from fastapi.testclient import TestClient
import pytest

from yys import notifications
from yys.console.api import create_app
from yys.console.history import load_queue_history
from yys.console.completions import completion_notice
from yys.console.service import ConsoleService
from yys.notifications import PushConfig, PushError, PushNotifications, TaskNotice, send_push


@pytest.mark.parametrize(('provider', 'url', 'reply', 'fields'), [
    ('wxpusher', 'https://wxpusher.zjiecode.com/api/send/message',
     {'code': 1000, 'data': [{'code': 1000}]},
     {'appToken': 'fixture-token', 'uids': ['UID_fixture'], 'summary': '探索已完成', 'contentType': 1}),
    ('pushplus', 'https://www.pushplus.plus/send', {'code': 200, 'data': 'accepted-fixture'},
     {'token': 'fixture-token', 'title': '探索已完成', 'template': 'txt', 'channel': 'wechat'}),
])
def test_provider_request_shape(monkeypatch, provider, url, reply, fields):
    def post(address, payload):
        assert address == url
        assert payload == {'content': '已确认进度 3/3', **fields}
        return reply

    monkeypatch.setattr(notifications, '_post_json', post)
    send_push(PushConfig(provider=provider, token='fixture-token', uid='UID_fixture'),
              '探索已完成', '已确认进度 3/3')


def test_wxpusher_checks_recipient_result_without_echoing_provider_text(monkeypatch):
    monkeypatch.setattr(notifications, '_post_json',
                        lambda *_: {'code': 1000, 'data': [{'code': 1001, 'status': 'fixture-secret'}]})
    config = PushConfig(token='fixture-secret', uid='UID_fixture')
    with pytest.raises(PushError, match='状态码 1001') as caught:
        send_push(config, '测试', '正文')
    assert config.token not in str(caught.value)
    assert config.token not in repr(config)


@pytest.mark.parametrize('separator', [',', '，', ';', '；'])
def test_wxpusher_rejects_multiple_recipients_before_network_request(monkeypatch, separator):
    def unexpected_request(*args):
        pytest.fail('Invalid credentials reached the network transport')

    monkeypatch.setattr(notifications, '_post_json', unexpected_request)
    config = PushConfig(token='fixture-token', uid=f'UID_first{separator}UID_second')
    with pytest.raises(ValueError, match='请填写单个接收人 UID'):
        send_push(config, '测试', '正文')


def test_config_is_write_only_and_test_uses_saved_credentials(tmp_path, monkeypatch):
    requests = []
    monkeypatch.setattr(notifications, '_post_json',
                        lambda url, body: requests.append((url, body)) or {'code': 200})
    svc = ConsoleService(tmp_path, start_scheduler=False)
    with TestClient(create_app(svc, owns_service=True), client=('127.0.0.1', 1234)) as client:
        path = '/api/notifications'
        assert client.get(path).json() == {
            'enabled': False, 'provider': 'wxpusher', 'on_success': True, 'on_failure': True,
            'on_preview': True, 'task_keys': None, 'uid': '', 'has_token': False,
            'quiet_hours': {'enabled': False, 'start': '23:00', 'end': '08:00'},
        }
        assert client.post(path + '/test').status_code == 400
        assert client.put(path, json={'enabled': True, 'token': 'first-secret'}).status_code == 400
        client.put(path, json={'token': 'first-secret', 'uid': 'UID_fixture'}).raise_for_status()
        updated = client.put(path, json={'provider': 'pushplus'}).json()
        assert not updated['has_token'] and updated['uid'] == ''
        assert client.post(path + '/test').status_code == 400

        saved = client.put(path, json={'token': '  fresh-secret  ', 'on_success': False,
                                       'on_preview': False, 'task_keys': []}).json()
        assert not saved['enabled'] and saved['has_token'] and 'token' not in saved
        assert not saved['on_preview'] and saved['task_keys'] == []
        for changes in ({'task_keys': 'mail'}, {'task_keys': [1]}, {'task_keys': ['领取邮箱']}, {'on_preview': 0}):
            assert client.put(path, json=changes).status_code == 400
        patched = client.put(path, json={'on_failure': True}).json()
        assert patched == saved
        assert 'fresh-secret' not in client.get(path).text
        assert requests == []

        reply = client.post(path + '/test')
        assert reply.json() == {'accepted': True, 'provider': 'pushplus'}
        assert requests[0][1]['token'] == 'fresh-secret'
        assert '测试' in requests[0][1]['title']
        assert client.put(path, json={'token': ''}).json()['has_token'] is False


def test_existing_delivery_key_with_default_scope_and_preview_settings():
    old = {'enabled': True, 'provider': 'pushplus', 'on_success': True, 'on_failure': False,
           'uid': '', 'token': 'legacy-fixture'}
    recorded_key = hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest()
    assert PushConfig(**old).delivery_key() == recorded_key
    assert PushConfig(**old, task_keys=[]).delivery_key() != recorded_key
    assert PushConfig(**old, on_preview=False).delivery_key() != recorded_key


def test_cached_settings_follow_atomic_updates_corruption_and_removal(tmp_path):
    primary, other = PushNotifications(tmp_path), PushNotifications(tmp_path)
    try:
        primary.save({'task_keys': ['solo', 'solo', 'mail'], 'on_preview': False})
        original = primary._load()
        assert original.task_keys == ('mail', 'solo') and primary._load() is original

        other.save({'task_keys': ['duel', 'bond']})
        assert primary.view()['task_keys'] == ['bond', 'duel']
        primary.path.write_text('{invalid json', encoding='utf8')
        with pytest.raises(PushError, match='无法读取消息推送配置'):
            primary.view()
        primary.path.unlink()
        assert primary.view()['task_keys'] is None and primary.view()['on_preview'] is True
        other.save({'task_keys': ['weekly_shop']})
        assert primary.view()['task_keys'] == ['weekly_shop']
    finally:
        primary.close()
        other.close()


def test_console_filters_by_task_key_and_successful_preview_without_losing_history(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(notifications, '_post_json', lambda _url, payload: sent.append(payload) or {'code': 200})
    service = ConsoleService(tmp_path, start_scheduler=False)
    try:
        service.add_device({'id': 'd1', 'serial': 'fake'})
        service.notifications.save({'enabled': True, 'provider': 'pushplus', 'token': 'fixture',
                                    'task_keys': ['hyakki', 'mail', 'barrier_card'], 'on_preview': False})
        cases = [
            ('weekly_shop', 'done', {}),
            ('hyakki', 'done', {'previewed': True}),
            ('hyakki', 'failed', {}),
            ('mail', 'done', {}),
            ('barrier_card', 'skipped', {'missing_card_types': ['太鼓']}),
        ]
        for task, status, details in cases:
            service.enqueue('d1', task=task)
            item = service._pop_next_pending('d1')
            item.status, item.run_id = status, f'{task}-{status}'
            item.result = {'details': details}
            service._handle_item_finished('d1', item)
        service.notifications.close(flush=True)
        assert [payload['content'].split('运行编号 ')[-1].splitlines()[0] for payload in sent] == [
            'hyakki-failed', 'mail-done', 'barrier_card-skipped',
        ]
        assert len(load_queue_history(tmp_path)) == len(cases)
    finally:
        service.close()


def test_console_push_uses_durable_outcome_without_waiting_for_network(tmp_path, monkeypatch):
    began = Event()
    release = Event()
    sent = []

    def post(url, payload):
        sent.append(payload)
        if len(sent) == 1:
            began.set()
            assert release.wait(5), 'Console waited for the provider before allowing another task'
            return {'code': 200}
        return {'code': 429, 'msg': 'fixture-secret'}

    monkeypatch.setattr(notifications, '_post_json', post)
    svc = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake', 'name': 'MuMu 主号'})
        svc.notifications.save({'enabled': True, 'provider': 'pushplus', 'token': 'fixture-secret'})
        for task in ('solo', 'mail', 'foster'):
            svc.enqueue('d1', task=task)

        first = svc._pop_next_pending('d1')
        first.status, first.completed, first.progress_target = 'done', 3, 3
        first.run_id = 'test-run-one'
        svc._handle_item_updated('d1', first)  # A late progress snapshot must not claim the finish.
        svc._handle_item_finished('d1', first)
        svc._handle_item_finished('d1', first)  # Replayed completion is ignored.
        assert began.wait(2)
        assert svc.get_queue('d1')[0]['status'] == 'done'

        second = svc._pop_next_pending('d1')
        second.status, second.error = 'failed', 'private-config-path'
        svc._handle_item_finished('d1', second)
        third = svc._pop_next_pending('d1')
        third.status = 'skipped'
        svc._handle_item_finished('d1', third)
        assert len(load_queue_history(tmp_path)) == 3
        assert len(sent) == 1

        release.set()
        svc.notifications.close(flush=True)
        assert len(sent) == 2
        assert '已确认进度 3/3' in sent[0]['content']
        assert '设备 MuMu 主号' in sent[0]['content']
        assert '运行编号 test-run-one' in sent[0]['content']
        assert '失败' in sent[1]['title'] and 'private-config-path' not in sent[1]['content']
        warning, = svc.query_logs('d1', search='消息推送失败')
        assert warning['level'] == 'WARNING' and '429' in warning['message']
        assert 'fixture-secret' not in warning['message']
        assert [item['status'] for item in svc.get_queue('d1')] == ['done', 'failed', 'skipped']
    finally:
        release.set()
        svc.close()


@pytest.mark.parametrize('change', [{'enabled': False}, {'task_keys': []}, {'on_preview': False}])
def test_disabling_config_invalidates_queued_sends(tmp_path, monkeypatch, change):
    began, release = Event(), Event()
    sent = []

    def post(url, payload):
        sent.append(payload)
        began.set()
        assert release.wait(5)
        return {'code': 200}

    monkeypatch.setattr(notifications, '_post_json', post)
    push = PushNotifications(tmp_path)
    try:
        push.save({'enabled': True, 'provider': 'pushplus', 'token': 'fixture-secret', 'on_failure': False})
        push.publish(TaskNotice('过滤掉的失败', 'failed', 'now'), pytest.fail)
        push.publish(TaskNotice('第一个任务', 'done', 'now'), pytest.fail)
        assert began.wait(2)
        push.publish(TaskNotice('等待中的任务', 'done', 'now', task_key='hyakki', previewed=True), pytest.fail)
        push.save(change)
    finally:
        release.set()
        push.close(flush=True)
    assert len(sent) == 1 and '第一个任务' in sent[0]['title']


def test_only_verified_empty_barrier_inventory_pushes_a_skip(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(notifications, '_post_json', lambda _url, payload: sent.append(payload) or {'code': 200})
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    try:
        service.add_device({'id': 'd1', 'serial': 'fake'})
        service.notifications.save({'enabled': True, 'provider': 'pushplus', 'token': 'fixture', 'on_failure': False})
        for error, details in (('', {'invite_count': 6}), ('', {'invite_list_nonempty': True}),
                               ('skipped by user', {'missing_card_types': ['太鼓']}),
                               ('', {'missing_card_types': ['斗鱼', '太鼓']})):
            service.enqueue('d1', task='barrier_card')
            item = service._pop_next_pending('d1')
            item.status, item.error = 'skipped', error
            item.result = {'status': 'skipped', 'details': details}
            service._handle_item_finished('d1', item)
            service._handle_item_finished('d1', item)
        service.notifications.close(flush=True)
        notice, = sent
        assert '所选卡种无库存' in notice['title']
        assert '斗鱼 → 太鼓' in notice['content']
    finally:
        service.close()


def test_completed_goal_notice_reports_why_investigation_stopped():
    notice = completion_notice({
        'task': 'investigation', 'task_name': '探查', 'status': 'done', 'error': '',
        'finished_at': 'now', 'completed': 0, 'progress_target': 3, 'device_name': 'MuMu', 'run_id': 'hunt-1',
        'result': {'reason': '已发现「火灵」×2', 'details': {'goal_met': True}},
    })
    title, body = notice.message()
    assert '探查 · 已完成' in title
    assert '已发现「火灵」×2' in body and '0/3' not in body


def test_card_preview_notice_names_the_operation_and_shows_the_reward():
    notice = completion_notice({
        'task': 'barrier_card', 'task_name': '放置结界卡', 'status': 'done', 'error': '',
        'finished_at': 'now', 'completed': 1, 'progress_target': 1, 'device_name': 'MuMu', 'run_id': 'preview-1',
        'result': {'reason': '已预览太鼓 24 小时，勾玉 +8/小时', 'details': {'previewed': True}},
    })
    title, body = notice.message()
    assert '仅预览' in title and '勾玉 +8/小时' in body


@pytest.mark.parametrize('sending', [False, True], ids=['queued', 'interrupted-send'])
def test_notification_recovers_only_if_sending_had_not_started(tmp_path, monkeypatch, sending):
    def open_service():
        return ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)

    sent = []
    monkeypatch.setattr(notifications, '_post_json', lambda _url, payload: sent.append(payload) or {'code': 200})
    service = open_service()
    try:
        service.add_device({'id': 'd1', 'serial': 'fake'})
        service.notifications.save({'enabled': True, 'provider': 'pushplus', 'token': 'fixture'})
        with monkeypatch.context() as executor:
            executor.setattr(service.notifications, 'publish', lambda *a, **kw: False)
            service.enqueue('d1', task='mail')
            item = service._pop_next_pending('d1')
            item.status = 'done'
            service._handle_item_finished('d1', item)
        if sending:
            assert service._begin_push(f'{item.id}-{item.attempt_id}')
    finally:
        service.close()

    reopened = open_service()
    try:
        reopened.notifications.close(flush=True)
        saved, = load_queue_history(tmp_path)
        assert saved.get('push_status') == ('unknown' if sending else None)
        assert len(sent) == (0 if sending else 1)
    finally:
        reopened.close()

    reopened = open_service()
    try:
        reopened.notifications.close(flush=True)
        assert len(sent) == (0 if sending else 1)
    finally:
        reopened.close()
