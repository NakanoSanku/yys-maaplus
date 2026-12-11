import base64
from datetime import datetime
from hashlib import sha256
import hmac
import json
from urllib.parse import parse_qs, urlsplit

from PIL import Image
import pytest

from yys import notifications
from yys.notification_channels import failure_image, provider_request
from yys.notifications import PushConfig, PushError, PushNotifications, TaskNotice


def test_signed_webhooks_and_telegram_photo_request():
    key = 'test-signing-key'
    feishu = PushConfig(provider='feishu', token='test', signing_secret=key)
    payload = json.loads(provider_request(feishu, 'title', 'message', timestamp=123).data)
    assert payload['msg_type'] == 'interactive' and payload['timestamp'] == '123'
    assert payload['sign'] == base64.b64encode(hmac.new(f'123\n{key}'.encode(), b'', sha256).digest()).decode()
    ding = PushConfig(provider='dingtalk', token='test', signing_secret=key)
    request = provider_request(ding, 'title', 'message', timestamp=123)
    params = parse_qs(urlsplit(request.full_url).query)
    assert params['timestamp'] == ['123000']
    assert params['sign'] == [base64.b64encode(hmac.new(key.encode(), f'123000\n{key}'.encode(), sha256).digest()).decode()]
    assert json.loads(request.data)['msgtype'] == 'markdown'
    telegram = PushConfig(provider='telegram', token='01:sample', uid='42')
    photo = provider_request(telegram, 'title', 'message', image=b'image-fixture')
    assert photo.full_url.endswith('/sendPhoto') and b'image-fixture' in photo.data
    assert b'name="chat_id"' in photo.data and photo.get_header('Content-type').startswith('multipart/form-data')


def test_scoped_failure_image_and_routing_with_retry_and_summary(tmp_path, monkeypatch):
    folder = tmp_path / '.maaplus/runs/safe-run/failures/report/images'
    folder.mkdir(parents=True)
    Image.new('RGB', (1280, 720), 'blue').save(folder / 'frame-1-last-frame.png')
    assert 0 < len(failure_image(tmp_path, 'safe-run')) <= 200 * 1024
    assert not failure_image(tmp_path, '../safe-run')
    assert not failure_image(tmp_path, 'missing-run')
    service = PushNotifications(tmp_path)
    service.lan_base_url = 'http://192.168.1.42:8000'
    view = service.save({'enabled': True, 'lan_deep_links': True, 'channels': {
        '响应': {'provider': 'telegram', 'enabled': True, 'token': '01:x', 'uid': '9',
                'severities': ['CRITICAL']},
        '日报': {'provider': 'pushplus', 'enabled': True, 'token': 'private-token', 'severities': ['INFO']},
    }})
    assert 'private-token' not in json.dumps(view)
    calls = []
    def sender(target, title, message, *, notice, image):
        calls.append((target.provider, notice, image, message))
        if len(calls) == 1:
            raise PushError('temporary', retryable=True)
    monkeypatch.setattr(notifications, 'send_push', sender)
    monkeypatch.setattr(notifications, 'RETRY_DELAYS', (0, 0, 0))
    notice = TaskNotice('副本', 'failed', datetime.now().isoformat(), device_id='d1', task_key='solo',
                        run_id='safe-run', error_category='账号被顶')
    for _ in range(5):
        assert service.publish(notice, lambda error: pytest.fail(error))
    service.close(flush=True)
    assert [call[1].occurrences for call in calls] == [1, 1, 5]
    assert all(p == 'telegram' and img and '/#/device/d1?run=safe-run' in text for p, _, img, text in calls)


def test_report_context_restricts_values_and_filters_cut_in_tasks(tmp_path):
    from yys.notification_channels import failure_context
    base = tmp_path / '.maaplus/runs/run1/failures'
    for stamp, name, phase in [('1', '邮件', 'WAIT_REWARD'), ('2', '寄养', 'private-token')]:
        folder = base / stamp
        folder.mkdir(parents=True)
        (folder / 'summary.json').write_text(json.dumps({
            'run_id': 'run1', 'task': name, 'phase': phase, 'scene': '庭院', 'classification': 'INPUT_INEFFECTIVE',
            'error': {'message': 'private-token'}}, ensure_ascii=False), encoding='utf8')
    context, report = failure_context(tmp_path, 'run1', '邮件')
    assert report == base / '1' and context == {'scene': '庭院', 'phase': 'WAIT_REWARD', 'stuck_class': 'INPUT_INEFFECTIVE'}
    assert 'phase' not in failure_context(tmp_path, 'run1', '寄养')[0]
    assert failure_context(tmp_path, '../run1', '邮件') == ({}, None)


def test_channel_patch_preserves_both_saved_credentials_and_other_channels(tmp_path):
    service = PushNotifications(tmp_path)
    try:
        service.save({'enabled': True, 'channels': {
            'a': {'provider': 'feishu', 'enabled': True, 'token': 'synthetic_a', 'signing_secret': 'synthetic_sign'},
            'b': {'provider': 'pushplus', 'enabled': True, 'token': 'synthetic_b'},
        }})
        visible = service.save({'channels': {'a': {'on_success': False}}})
        assert visible['channels']['a']['has_signing_secret'] and not visible['channels']['a']['on_success']
        assert 'synthetic' not in json.dumps(visible)
        private = service.config_snapshot().channels
        assert private['a']['token'] == 'synthetic_a' and private['a']['signing_secret'] == 'synthetic_sign'
        assert private['b']['token'] == 'synthetic_b'
    finally:
        service.close()


def test_delayed_retry_leaves_send_queue_available(tmp_path, monkeypatch):
    from threading import Event

    settings = PushNotifications(tmp_path)
    settings.save({'provider': 'pushplus', 'enabled': True, 'token': 'offline'})
    monkeypatch.setattr(notifications, 'RETRY_DELAYS', (300,))
    second_delivered = Event()
    calls = []

    def sender(target, title, message, *, notice):
        calls.append(notice.task_key)
        if notice.task_key == 'mail' and calls.count('mail') == 1:
            raise PushError('offline retry', retryable=True)
        if notice.task_key == 'foster':
            second_delivered.set()

    monkeypatch.setattr(notifications, 'send_push', sender)
    try:
        finished = datetime.now().isoformat()
        for task in ('mail', 'foster'):
            assert settings.publish(TaskNotice(task, 'done', finished, task_key=task), pytest.fail)
        assert second_delivered.wait(2) and calls == ['mail', 'foster']
    finally:
        settings.close(flush=True)
    assert calls == ['mail', 'foster', 'mail']


def test_daily_digest_is_delivered_with_success_task_and_quiet_filters(tmp_path, monkeypatch):
    service = PushNotifications(tmp_path)
    service.save({'provider': 'pushplus', 'enabled': True, 'token': 'offline', 'on_success': False,
                  'task_keys': ['mail'], 'quiet_hours': {'enabled': True}})
    received = []
    monkeypatch.setattr(notifications, 'send_push', lambda *args, notice: received.append(notice.task_key))
    settled = []
    notice = TaskNotice('每日资源战报', 'done', '2026-12-09T23:30:00', task_key='daily_digest')
    try:
        assert service.destination_for(notice)
        assert service.publish(notice, pytest.fail, on_settled=settled.append)
    finally:
        service.close(flush=True)
    assert received == ['daily_digest'] and settled == ['sent']
