from contextlib import contextmanager
from datetime import datetime, timezone
from email.message import Message
from io import BytesIO
import json
from threading import Event
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlsplit
from urllib.request import HTTPHandler, build_opener
from urllib.response import addinfourl

from fastapi.testclient import TestClient
import pytest

from yys import notifications
from yys.console.api import create_app
from yys.console.history import load_queue_history
from yys.console.service import ConsoleService
from yys.notifications import PushConfig, PushError, QuietHours, TaskNotice, quiet_hours_suppress, send_push


WEBHOOK_URL = 'http://ntfy.local:8080/path-secret?token=query-secret'
FORM = 'application/x-www-form-urlencoded'


@pytest.fixture
def transport(monkeypatch):
    class OfflineTransport:
        requests = []
        status = 204
        failure = None

        @contextmanager
        def open(self, request, *, timeout):
            assert timeout == notifications.SEND_TIMEOUT
            self.requests.append(request)
            if self.failure:
                raise self.failure
            yield self

        def getcode(self):
            return self.status

    offline = OfflineTransport()
    monkeypatch.setattr(notifications, 'build_opener', lambda *_: offline)
    return offline


@pytest.mark.parametrize(('content_type', 'template'), [
    ('application/json', '{"title":"{title}","message":{"text":"{content}"},"flags":{}}'),
    (FORM, 'title={title}&content={content}&name=hello+world&tag=&tag=%2B'),
    ('text/plain', '{title}\n{content}'),
])
def test_webhook_post_renders_without_reinterpreting_message_text(transport, content_type, template):
    title = '探索 "标题"\n第二行 {content}'
    content = '正\\文 & x=2 + 50% #\n\t😂'
    config = PushConfig(provider='webhook', url=WEBHOOK_URL, method='POST', content_type=content_type,
                        body_template=template, headers={'Authorization': 'Bearer header-secret'})
    send_push(config, title, content)
    request, = transport.requests
    assert request.full_url == WEBHOOK_URL and request.get_method() == 'POST'
    assert request.get_header('Content-type') == content_type
    assert request.get_header('Authorization') == 'Bearer header-secret'
    rendered = request.data.decode('utf-8')
    if content_type == 'application/json':
        assert json.loads(rendered) == {'title': title, 'message': {'text': content}, 'flags': {}}
    elif content_type == FORM:
        assert parse_qsl(rendered, keep_blank_values=True) == [
            ('title', title), ('content', content), ('name', 'hello world'), ('tag', ''), ('tag', '+'),
        ]
    else:
        assert rendered == f'{title}\n{content}'


def test_get_appends_query_and_renders_task_metadata(transport):
    config = PushConfig(provider='webhook', url=WEBHOOK_URL, method='GET',
                        body_template='?s={status}&t={task}&device={device}&time={time}&text={content}')
    notice = TaskNotice('一键领取奖励', 'failed', '2026-12-07T01:02:03+08:00', device_name='模拟器 #1')
    send_push(config, '标题', '报错 & x=1\n', notice=notice)
    request, = transport.requests
    assert request.get_method() == 'GET' and request.data is None
    assert parse_qsl(urlsplit(request.full_url).query) == [
        ('token', 'query-secret'), ('s', 'failed'), ('t', notice.task_name), ('device', notice.device_name),
        ('time', notice.finished_at), ('text', '报错 & x=1\n'),
    ]


@pytest.mark.parametrize(('content_type', 'template'), [
    ('application/json', '{"title":"{secret-slot}"}'),
    (FORM, 'title=%7Bsecret-slot%7D'),
    ('text/plain', '{secret-slot}'),
])
def test_unknown_placeholders_are_rejected_without_echoing_input(content_type, template):
    with pytest.raises(ValueError, match='未知占位符') as caught:
        PushConfig(provider='webhook', url=WEBHOOK_URL, content_type=content_type, body_template=template)
    assert 'secret-slot' not in str(caught.value)


@pytest.mark.parametrize('changes', [
    {'method': 'PUT'}, {'content_type': 'text/html'}, {'body_template': '{"text": {title}}'},
    {'body_template': '{"text": "{title}", "number": NaN}'},
    {'method': 'GET', 'body_template': 'bad-query'},
    {'url': ''}, {'url': 'file:///path-secret'}, {'url': 'https://query-secret:pass@localhost/'},
    {'url': 'https://localhost:bad/path-secret'}, {'url': 'http://[::1]ignore/path-secret'},
    {'headers': ['Bearer header-secret']}, {'headers': {'Bad Name': 'header-secret'}},
    {'headers': {'Authorization': 'header-secret\nAnother: injected'}},
])
def test_malformed_webhook_fields_never_echo_secrets(changes):
    with pytest.raises(ValueError) as caught:
        PushConfig(**{'provider': 'webhook', 'url': WEBHOOK_URL, **changes})
    assert 'secret' not in str(caught.value)


@pytest.mark.parametrize('status', [200, 201, 204, 299, 300, 404, 500])
def test_status_alone_determines_webhook_acceptance(transport, status):
    transport.status = status
    config = PushConfig(provider='webhook', url=WEBHOOK_URL)
    if status < 300:
        send_push(config, '标题', '正文')
        assert json.loads(transport.requests[0].data) == {'title': '标题', 'content': '正文'}
    else:
        with pytest.raises(PushError, match=rf'HTTP {status}（http://ntfy.local）') as caught:
            send_push(config, '标题', '正文')
        assert 'secret' not in str(caught.value)


@pytest.mark.parametrize('location', [
    'http://another.local/redirect-secret', 'http://ntfy.local:8080/redirect-secret',
])
def test_redirect_does_not_repeat_request_or_expose_location(monkeypatch, location):
    requests = []

    class RedirectingHandler(HTTPHandler):
        def http_open(self, request):
            requests.append(request)
            headers = Message()
            headers['Location'] = location
            result = addinfourl(BytesIO(b'response-secret'), headers, request.full_url, 302)
            result.msg = 'reply-secret'
            return result

    monkeypatch.setattr(notifications, 'build_opener', lambda *handlers: build_opener(*handlers, RedirectingHandler()))
    config = PushConfig(provider='webhook', url=WEBHOOK_URL, method='GET', body_template='text={content}',
                        headers={'Authorization': 'Bearer header-secret'})
    with pytest.raises(PushError, match='HTTP 302') as caught:
        send_push(config, '标题', '正文')
    assert len(requests) == 1
    assert 'secret' not in str(caught.value)


def test_webhook_api_round_trip_keeps_write_only_values_and_tests_during_quiet_hours(tmp_path, transport, monkeypatch):
    class LateNight(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 7, 23, 30).astimezone(tz)

    monkeypatch.setattr(notifications, 'datetime', LateNight)
    service = ConsoleService(tmp_path, start_scheduler=False)
    path = '/api/notifications'
    with TestClient(create_app(service, owns_service=True), client=('127.0.0.1', 1234)) as client:
        headers = {'Authorization': 'Bearer header-secret', 'X-Api-Key': 'another-secret'}
        quiet = {'enabled': True, 'start': '23:00', 'end': '08:00'}
        payload = {'provider': 'webhook', 'url': WEBHOOK_URL, 'headers': headers, 'quiet_hours': quiet,
                   'body_template': '{"status":"{status}","time":"{time}"}'}
        put = client.put(path, json=payload)
        put.raise_for_status()
        get = client.get(path)
        assert put.json() == get.json()
        for response in (put, get):
            assert response.headers['Cache-Control'] == 'no-store'
            assert 'secret' not in response.text and 'Authorization' not in response.text
        view = get.json()
        assert not view['enabled'] and view['quiet_hours'] == quiet
        assert view['url_origin'] == 'http://ntfy.local' and view['has_headers']
        assert 'url' not in view and 'headers' not in view
        assert WEBHOOK_URL not in repr(service.notifications._load())

        assert client.put(path, json=[payload]).status_code == 400
        for changes in ({'body_template': '{"text":"{private-slot}"}'}, {'quiet_hours': {'start': '24:00'}}):
            assert client.put(path, json=changes).status_code == 400
        assert client.put(path, json={'on_failure': False}).json()['has_headers']
        assert client.post(path + '/test').json() == {'accepted': True, 'provider': 'webhook'}
        request, = transport.requests
        assert request.full_url == WEBHOOK_URL and request.get_header('Authorization') == headers['Authorization']
        message = json.loads(request.data)
        assert message['status'] == 'test' and datetime.fromisoformat(message['time']).hour == 23
        assert client.put(path, json={'headers': {}}).json()['has_headers'] is False
        assert client.put(path, json={'provider': 'pushplus'}).json()['has_token'] is False
        assert client.put(path, json={'provider': 'webhook'}).status_code == 400
        assert 'secret' not in service.notifications.path.read_text(encoding='utf-8')


@pytest.mark.parametrize('timeout', [False, True])
def test_webhook_transport_errors_are_redacted_in_log_and_test_response(tmp_path, transport, timeout):
    raw = WEBHOOK_URL + ' Authorization: Bearer header-secret'
    transport.failure = (URLError(TimeoutError(raw)) if timeout else
                         HTTPError(WEBHOOK_URL, 401, raw, None, BytesIO(raw.encode())))
    service = ConsoleService(tmp_path, start_scheduler=False)
    with TestClient(create_app(service, owns_service=True), client=('127.0.0.1', 1234)) as client:
        service.add_device({'id': 'offline', 'serial': 'fake'})
        service.notifications.save({'enabled': True, 'provider': 'webhook', 'url': WEBHOOK_URL,
                                    'headers': {'Authorization': 'Bearer header-secret'}})
        service.enqueue('offline', task='mail')
        item = service._pop_next_pending('offline')
        item.status = 'failed'
        service._handle_item_finished('offline', item)
        service.notifications.close(flush=True)
        warning, = service.query_logs('offline', search='消息推送失败')
        response = client.post('/api/notifications/test')
        assert warning['level'] == 'WARNING' and response.status_code == 400
        for message in (warning['message'], response.json()['detail']):
            assert 'http://ntfy.local' in message and 'secret' not in message and 'Authorization' not in message
            assert ('超时' if timeout else 'HTTP 401') in message
        history, = load_queue_history(tmp_path)
        assert history.get('push_status') == ('unknown' if timeout else None)


@pytest.mark.parametrize(('hours', 'time', 'status', 'suppressed'), [
    (QuietHours(), '23:30:00', 'done', False),
    (QuietHours(True), '22:59:59', 'done', False),
    (QuietHours(True), '23:00:00', 'done', True),
    (QuietHours(True), '00:00:00', 'done', True),
    (QuietHours(True), '07:59:59', 'done', True),
    (QuietHours(True), '08:00:00', 'done', False),
    (QuietHours(True), '23:30:00', 'failed', False),
    (QuietHours(True), '23:30:00', 'skipped', False),
    (QuietHours(True), '23:30:00', 'test', False),
    (QuietHours(True, '13:00', '14:00'), '13:00:00', 'done', True),
    (QuietHours(True, '13:00', '14:00'), '14:00:00', 'done', False),
    (QuietHours(True, '13:00', '13:00'), '13:00:00', 'done', False),
])
def test_quiet_hours_pure_classification(hours, time, status, suppressed):
    assert quiet_hours_suppress(hours, status, datetime.fromisoformat(f'2026-12-07T{time}')) is suppressed


def test_console_discards_completed_notices_at_finish_and_keeps_failures_and_stock_alerts(tmp_path, transport):
    service = ConsoleService(tmp_path, start_scheduler=False)
    try:
        service.add_device({'id': 'offline', 'name': '测试模拟器', 'serial': 'fake'})
        service.notifications.save({'enabled': True, 'provider': 'webhook', 'url': WEBHOOK_URL,
                                    'quiet_hours': {'enabled': True, 'start': '23:00', 'end': '08:00'}})
        for task, status, local_time in [('mail', 'done', '07:59:59'), ('mail', 'failed', '07:59:59'),
                                         ('barrier_card', 'skipped', '07:59:59'), ('mail', 'done', '08:00:00')]:
            service.enqueue('offline', task=task)
            item = service._pop_next_pending('offline')
            item.status = status
            finished = datetime.fromisoformat(f'2026-12-07T{local_time}').astimezone(timezone.utc)
            item.finished_at = finished.isoformat().replace('+00:00', 'Z')  # Persisted timestamps can be UTC.
            item.result = {'details': {'missing_card_types': ['太鼓']}} if task == 'barrier_card' else {}
            service._handle_item_finished('offline', item)
        service.notifications.close(flush=True)
        completed = [json.loads(request.data)['title'] for request in transport.requests]
        assert len(completed) == 3
        assert all(outcome in title for outcome, title in zip(('失败', '所选卡种无库存', '已完成'), completed))
        logged, = service.query_logs('offline', search='免打扰时段')
        assert logged['level'] == 'INFO'
        assert len(load_queue_history(tmp_path)) == 4
    finally:
        service.close()

    reopened = ConsoleService(tmp_path, start_scheduler=False)
    try:
        reopened.notifications.close(flush=True)
        assert len(transport.requests) == 3
    finally:
        reopened.close()


def test_enabling_quiet_hours_rechecks_queued_completion_times_and_keeps_failures(tmp_path, transport, caplog):
    entered, release = Event(), Event()
    push = notifications.PushNotifications(tmp_path)

    def begin_first():
        entered.set()
        return release.wait(5)

    try:
        with caplog.at_level('INFO', logger='yys.notifications'):
            push.save({'provider': 'webhook', 'url': WEBHOOK_URL, 'enabled': True})
            assert push.publish(TaskNotice('先前完成', 'done', '2026-12-07T16:00:00'), pytest.fail,
                                before_send=begin_first)
            assert entered.wait(2)
            done = TaskNotice('夜间完成', 'done', '2026-12-07T23:30:00')
            failure = TaskNotice('夜间失败', 'failed', done.finished_at)
            for notice in (done, failure):
                assert push.publish(notice, pytest.fail, destination=push.destination_for(notice))
            push.save({'quiet_hours': {'enabled': True}})
            release.set()
            push.close(flush=True)
        titles = [json.loads(request.data)['title'] for request in transport.requests]
        assert len(titles) == 2 and '先前完成' in titles[0] and '夜间失败' in titles[1]
        assert caplog.text.count('任务在免打扰时段内完成') == 1
    finally:
        release.set()
        push.close(flush=True)
