from io import BytesIO
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from yys import vault
from yys.bot_transports import dingtalk, dingtalk_event, feishu, feishu_event, telegram, telegram_event, _ding_hook
from yys.console.api import create_app
from yys.console.safety import approve_config
from yys.console.service import ConsoleService
from yys.remote_bot import BotCommands, Inbound, Reply, parse_command


@pytest.mark.parametrize('source,name,options', [
    ('/status', 'status', []), ('/shot "名字 空格"', 'shot', ['名字 空格']), ('/shot', 'shot', []),
    ('/shot DEMO fresh=false', 'shot', ['DEMO', 'fresh=false']), ('/queue demo', 'queue', ['demo']),
    ('/digest@bot', 'digest', []), ('/pending', 'pending', []), ('/pause', 'pause', []),
    ('/resume demo', 'resume', ['demo']), ('/skip', 'skip', []), ('/stop demo', 'stop', ['demo']),
    ('/run 领取邮箱 1 demo', 'run', ['领取邮箱', '1', 'demo']), ('/dismiss-hold demo', 'dismiss-hold', ['demo']),
])
def test_all_command_forms_are_parsed_exactly(source, name, options):
    assert parse_command(source) == (name, options)


def test_acl_never_triggers_a_device_before_auditing_and_deduplicates_events(tmp_path, monkeypatch):
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None)
    (tmp_path / 'config.toml').write_text('schema_version = 1\n', encoding='utf-8')
    service.add_device({'id': 'demo', 'name': '离线模拟器', 'serial': 'offline-bot'})
    frame = next(Path('tests/fixtures/live/courtyard').glob('*.png')).read_bytes()
    stamp = datetime.now(timezone.utc).isoformat()
    monkeypatch.setattr(service, 'get_screenshot_png', lambda *_: (frame, stamp))
    actions = []
    for name in ('start_device', 'pause_all', 'stop_all', 'resume_device', 'skip_all', 'dismiss_manual_hold'):
        monkeypatch.setattr(service, name, lambda *args, action=name: actions.append((action, args)))
    policy = {'enabled': True, 'allowed_chat_ids': ['testchat'], 'allowed_user_ids': ['operator']}
    commands = BotCommands(service)

    def dispatch(text, *, user='operator', event=None):
        return commands.dispatch(Inbound('telegram', user, 'testchat', event or uuid4().hex, text), policy)

    try:
        assert dispatch('/pause', user='stranger').status == 403
        assert not actions
        assert dispatch('/run solo --options={"buffs":true}').status == 403
        assert dispatch('/backup export').status == 403
        assert dispatch('/config').status == 403
        assert service.get_queue('demo') == []
        scanned = dispatch('/status')
        assert scanned.controls and '离线模拟器' in scanned.text
        for command in ('/shot', '/shot DEMO', '/shot 离线', '/shot 1'):
            shot = dispatch(command)
            assert shot.status == 200 and shot.image and shot.age_seconds is not None
        with Image.open(BytesIO(shot.image)) as image:
            assert image.format == 'JPEG' and image.width <= 900
        for command in ('/digest', '/pending', '/queue demo', '/pause', '/resume demo', '/skip',
                        '/stop', '/dismiss-hold demo'):
            assert dispatch(command).status == 200
        assert dispatch('/run mail', event='unapproved').status == 403
        approve_config(tmp_path / 'config.toml', 'schema_version = 1\n')
        assert dispatch('/run mail', event='retry').status == 200
        assert dispatch('/run mail', event='retry').status == 208
        assert [row['task'] for row in service.get_queue('demo')] == ['mail']
        assert actions[-1] == ('start_device', ('demo',))
        receipts = service.audit.page()['items']
        assert any(row['action'] == 'bot.denied' and row['status'] == 403 for row in receipts)
        assert any(row['action'] == 'bot.run' and row['status'] == 202 for row in receipts)
        assert all('operator' not in row['source'] for row in receipts)
    finally:
        service.close()


def test_read_only_bot_receipts_are_batched_and_controls_stay_durable(tmp_path, monkeypatch):
    service = ConsoleService(tmp_path, start_scheduler=False)
    commands = service.remote_bots.commands
    policy = {'enabled': True, 'allowed_chat_ids': ['testchat'], 'allowed_user_ids': ['operator']}
    observed = []
    monkeypatch.setattr(service, 'pause_all', lambda: observed.extend(json.loads(commands.receipts.read_text('utf-8'))))
    report = Inbound('telegram', 'operator', 'testchat', 'progress', '/status')
    pause = Inbound('telegram', 'operator', 'testchat', 'pause', '/pause')
    try:
        assert commands.dispatch(report, policy).status == 200
        assert commands.dispatch(report, policy).status == 208
        assert not commands.receipts.exists()
        assert commands.dispatch(pause, policy).status == 200
        assert len(observed) == 2
        assert BotCommands(service).dispatch(pause, policy).status == 208
    finally:
        service.close()


def test_receipt_write_failure_allows_the_platform_to_retry_the_same_event(tmp_path, monkeypatch):
    from yys import remote_bot

    service = ConsoleService(tmp_path, start_scheduler=False)
    commands = service.remote_bots.commands
    policy = {'enabled': True, 'allowed_chat_ids': ['testchat'], 'allowed_user_ids': ['operator']}
    request = Inbound('telegram', 'operator', 'testchat', 'pause-id', '/pause')
    reads = Inbound('telegram', 'operator', 'testchat', 'status-id', '/status')
    write_json = remote_bot.write_json
    written, paused = [], []

    def write(path, items, **kw):
        if path == commands.receipts:
            written.append(items)
            if len(written) == 1:
                raise PermissionError('receipt file temporarily locked')
        write_json(path, items, **kw)

    monkeypatch.setattr(remote_bot, 'write_json', write)
    monkeypatch.setattr(service, 'pause_all', lambda: paused.append(True))
    try:
        assert commands.dispatch(reads, policy).status == 200
        assert commands.dispatch(request, policy).status == 503
        assert not paused and not commands.receipts.exists()
        assert commands.dispatch(request, policy).status == 200
        assert commands.dispatch(request, policy).status == 208
        assert BotCommands(service).dispatch(request, policy).status == 208
        assert paused == [True] and len(written[1]) == 2
    finally:
        service.close()


def test_bot_disable_then_enable_restarts_even_when_the_final_config_matches(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False)
    bot = service.remote_bots
    entered, retiring, release, restarted = (Event() for _ in range(4))
    calls = []

    def connector(config, stop, _accept):
        calls.append(config)
        if len(calls) == 1:
            entered.set()
            assert stop.wait(5)
            retiring.set()
            assert release.wait(5)
        else:
            restarted.set()
            stop.wait(5)

    bot.connectors = {'telegram': connector}
    try:
        bot.configure('telegram', {'enabled': True, 'token': '123456789:' + 'a' * 36, 'allowed_chat_ids': ['123']})
        assert entered.wait(5)
        bot.configure('telegram', {'enabled': False})
        assert retiring.wait(5)
        during = bot.configure('telegram', {'enabled': True})['channels']['telegram']
        assert during['enabled'] and not during['running']
        release.set()
        assert restarted.wait(5)
        assert len(calls) == 2 and calls[0] == calls[1]
        assert bot.status()['channels']['telegram']['running']
    finally:
        release.set()
        service.close()


def test_reconnect_delay_resets_after_a_stable_bot_connection(tmp_path, monkeypatch):
    from yys import remote_bot

    service = ConsoleService(tmp_path, start_scheduler=False)
    bot = service.remote_bots
    timestamps, delays = [0.0], []
    stop = Event()

    def wait(delay):
        delays.append(delay)
        return len(delays) == 4

    def connector(_config, _stop, _accept):
        if len(delays) == 2:
            timestamps[0] += 3600
        raise OSError('offline test connector disconnected')

    bot.connectors = {'telegram': connector}
    monkeypatch.setattr(remote_bot, 'monotonic', lambda: timestamps[0])
    monkeypatch.setattr(stop, 'wait', wait)
    try:
        bot._supervise('telegram', {}, stop)
        assert delays == [2, 4, 2, 4]
    finally:
        service.close()


def test_bot_cached_only_preview_does_not_trigger_capture(tmp_path, monkeypatch):
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.add_device({'id': 'demo', 'name': '验收设备', 'serial': 'offline-shot'})
    png = next(Path('tests/fixtures/live/courtyard').glob('*.png')).read_bytes()
    stale = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat()
    monkeypatch.setattr(service, 'get_screenshot_png', lambda *_: (png, stale))
    captures = []
    monkeypatch.setattr(service, 'capture_screenshot', captures.append)
    try:
        policy = {'enabled': True, 'allowed_chat_ids': ['testchat'], 'allowed_user_ids': ['operator']}
        request = Inbound('telegram', 'operator', 'testchat', 'cached', '/shot fresh=false')
        result = service.remote_bots.commands.dispatch(request, policy)
        assert result.status == 200 and result.age_seconds >= 1200 and result.image
        assert not captures
    finally:
        service.close()


def test_bot_credentials_are_masked_and_can_start_with_an_offline_connector(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False)
    bot = service.remote_bots
    replies = []
    delivered = Event()

    def stub(_settings, stop, accept):
        def respond(reply):
            replies.append(reply)
            delivered.set()
        accept(Inbound('telegram', '123', '123', 'update1', '/status', True), respond)
        stop.wait(5)

    bot.connectors = {'telegram': stub}
    with TestClient(create_app(service, owns_service=True)) as client:
        url = '/api/bots/telegram'
        token = '123456789:' + 'a' * 36
        response = client.put(url, json={'enabled': True, 'token': token, 'allowed_chat_ids': ['123']})
        assert response.is_success, response.text
        assert delivered.wait(2)
        assert len(replies) == 1 and replies[0].status == 200
        assert token not in client.get('/api/bots').text
        raw = bot.path.read_text('utf-8')
        if vault.available():
            assert token not in raw and 'windows-dpapi-v1' in raw
        assert client.put(url, json={'enabled': False, 'token': ''}).is_success
        assert client.get('/api/bots').json()['channels']['telegram']['has_token']


def test_telegram_long_poll_handles_card_and_multipart_image_without_network(monkeypatch):
    stop = Event()
    requests = []
    updates = [
        {'update_id': 1, 'message': {'date': int(time.time()), 'chat': {'id': 123, 'type': 'private'},
                                      'from': {'id': 123}, 'text': '/shot demo'}},
        {'update_id': 2, 'callback_query': {'id': 'callback', 'data': 'yys:/pause', 'from': {'id': 123},
                                           'message': {'chat': {'id': 123, 'type': 'private'}}}},
    ]

    def response(url, **kwargs):
        method = url.split('/')[-1]
        requests.append((method, kwargs))
        if method == 'getUpdates':
            if kwargs['fields']['offset'] == 3:
                stop.set()
                return {'ok': True, 'result': []}
            return {'ok': True, 'result': updates}
        return {'ok': True}

    monkeypatch.setattr('yys.bot_transports._http_json', response)
    telegram({'token': 'offline'}, stop, lambda event, respond: respond(Reply(200, event.text,
                                                                                  b'image' if event.event == '1' else None)))
    assert [call[0] for call in requests] == ['getUpdates', 'sendPhoto', 'sendMessage', 'answerCallbackQuery', 'getUpdates']
    assert requests[1][1]['files']['photo'] == ('device.jpg', 'image/jpeg', b'image')
    assert telegram_event({'update_id': 7, 'message': {'date': 100}}) is None


def test_feishu_and_dingtalk_event_shapes_and_strict_response_origin():
    oid = SimpleNamespace(open_id='ou_operator', user_id='member')
    current = str(int(time.time() * 1000))
    event = SimpleNamespace(
        header=SimpleNamespace(event_id='event-1'),
        event=SimpleNamespace(sender=SimpleNamespace(sender_type='user', sender_id=oid),
                              message=SimpleNamespace(message_type='text', create_time=current, chat_type='p2p',
                                                      chat_id='oc_test', content='{"text":"/status"}', mentions=[])),
    )
    message = feishu_event(event)
    assert message.user == 'ou_operator' and message.chat == 'oc_test' and message.text == '/status'
    event.event = SimpleNamespace(operator=oid, action=SimpleNamespace(value={'command': '/resume'}),
                                  context=SimpleNamespace(open_chat_id='oc_test'))
    assert feishu_event(event, card=True).text == '/resume'
    ding = dingtalk_event({'msgtype': 'text', 'createAt': current, 'senderStaffId': 'staff',
                           'conversationId': 'cid', 'msgId': 'message', 'text': {'content': '/status'}})
    assert ding.user == 'staff' and ding.event == 'message'
    data = {'userId': 'staff', 'spaceId': 'dtv1.card//IM_GROUP.cid+abc/==',
            'content': '{"cardPrivateData":{"params":{"command":"/pause"}}}'}
    card = dingtalk_event(data, card=True, event_id='card')
    assert (card.text, card.event, card.chat, card.private) == ('/pause', 'card', 'cid+abc/==', False)
    assert dingtalk_event({**data, 'spaceId': 'dtv1.card//IM_ROBOT.another-user'}, card=True) is None
    assert dingtalk_event({**data, 'spaceId': 'dtv1.card//IM_ROBOT.staff'}, card=True).private
    assert _ding_hook('https://oapi.dingtalk.com/robot/sendBySession?session=offline')
    assert not _ding_hook('https://oapi.dingtalk.com@127.0.0.1/robot/sendBySession')


def test_feishu_long_connection_decodes_p2_card_and_message_with_the_sdk(monkeypatch):
    pytest.importorskip('lark_oapi')
    import asyncio

    from lark_oapi.api.im.v1.resource.message import Message
    from lark_oapi.ws import client as sdk

    stop = Event()
    received, sent, acks = [], [], []
    member = {'open_id': 'ou_offline'}
    events = iter((
        ('im.message.receive_v1', {
            'sender': {'sender_type': 'user', 'sender_id': member},
            'message': {'message_type': 'text', 'create_time': str(int(time.time() * 1000)), 'chat_type': 'p2p',
                        'chat_id': 'oc_offline', 'content': json.dumps({'text': '/status'})},
        }),
        ('card.action.trigger', {
            'operator': member, 'context': {'open_chat_id': 'oc_offline'}, 'action': {'value': {'command': '/pause'}},
        }),
    ))

    class Socket:
        async def recv(self):
            source = next(events, None)
            if source is None:
                await asyncio.wait_for(asyncio.Event().wait(), 1)
            topic, body = source
            frame = sdk.Frame()
            frame.method = sdk.FrameType.DATA.value
            frame.service = 2
            frame.SeqID = 1
            frame.LogID = 1
            headers = {sdk.HEADER_TYPE: sdk.MessageType.EVENT.value, sdk.HEADER_MESSAGE_ID: topic,
                       sdk.HEADER_TRACE_ID: 'offline-trace', sdk.HEADER_SUM: '1', sdk.HEADER_SEQ: '0'}
            for key, value in headers.items():
                header = frame.headers.add()
                header.key = key
                header.value = value
            frame.payload = json.dumps({
                'schema': '2.0', 'header': {'event_id': topic, 'event_type': topic}, 'event': body,
            }).encode()
            return frame.SerializeToString()

        async def send(self, data):
            frame = sdk.Frame()
            frame.ParseFromString(data)
            if frame.method == sdk.FrameType.DATA.value:
                acks.append(json.loads(frame.payload))
                if len(acks) == 2:
                    stop.set()

        async def close(self):
            stop.set()

    async def connect(url, **_kwargs):
        assert url.startswith('wss://offline.feishu.cn/')
        return Socket()

    def discover(url, **params):
        assert url == 'https://open.feishu.cn' + sdk.GEN_ENDPOINT_URI
        assert params['fields']['AppID'] == 'offline-app'
        return {'code': 0, 'data': {'URL': 'wss://offline.feishu.cn/ws/v2?device_id=1&service_id=2'}}

    def create_message(_self, request, *_args):
        sent.append(request.request_body)
        return SimpleNamespace(success=lambda: True)

    def accept(incoming, respond):
        received.append(incoming)
        respond(Reply(200, '离线回执', controls=incoming.text == '/status'))

    monkeypatch.setattr(sdk.websockets, 'connect', connect)
    monkeypatch.setattr('yys.bot_transports._http_json', discover)
    monkeypatch.setattr(Message, 'create', create_message)
    feishu({'app_id': 'offline-app', 'secret_key': 'offline-secret'}, stop, accept)
    assert [(item.text, item.user, item.chat) for item in received] == [
        ('/status', 'ou_offline', 'oc_offline'), ('/pause', 'ou_offline', 'oc_offline')]
    assert [response['code'] for response in acks] == [200, 200]
    assert [message.msg_type for message in sent] == ['interactive', 'text']


def test_dingtalk_stream_routes_card_ack_and_uses_the_delivered_group_scope(monkeypatch):
    sdk = pytest.importorskip('dingtalk_stream')
    websockets = pytest.importorskip('websockets')
    from dingtalk_stream.handlers import CallbackHandler

    stop = Event()
    group = 'cid+offline/=='
    requests, acks, received = [], [], []
    items = iter((
        (sdk.ChatbotMessage.TOPIC, {
            'msgtype': 'text', 'createAt': int(time.time() * 1000), 'conversationId': group,
            'conversationType': '2', 'senderStaffId': 'staff', 'text': {'content': '/status'},
            'sessionWebhook': 'https://oapi.dingtalk.com/robot/sendBySession?session=offline',
        }),
        (CallbackHandler.TOPIC_CARD_CALLBACK, {
            'userId': 'staff', 'spaceId': f'dtv1.card//IM_GROUP.{group}',
            'content': json.dumps({'cardPrivateData': {'params': {'command': '/pause'}}}),
        }),
    ))

    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_exc):
            pass

        async def recv(self):
            topic, data = next(items)
            return json.dumps({'type': 'CALLBACK', 'specVersion': '1.0', 'data': json.dumps(data),
                               'headers': {'topic': topic, 'messageId': topic}})

        async def send(self, frame):
            acks.append(json.loads(frame))
            if len(acks) == 2:
                stop.set()

    def request(url, **kwargs):
        requests.append((url, kwargs))
        if url == sdk.DingTalkStreamClient.OPEN_CONNECTION_API:
            return {'endpoint': 'wss://offline.dingtalk.com/connect', 'ticket': 'local-only'}
        if url.endswith('/accessToken'):
            return {'accessToken': 'offline-token'}
        if url.endswith('/createAndDeliver'):
            return {'success': True, 'result': {'deliverResults': [{'success': True}]}}
        raise AssertionError(url)

    def accept(incoming, respond):
        received.append(incoming)
        respond(Reply(200, '离线回执', controls=incoming.text == '/status'))

    monkeypatch.setattr(websockets, 'connect', lambda *args, **kwargs: Socket())
    monkeypatch.setattr('yys.bot_transports._http_json', request)
    dingtalk({'app_id': 'offline-local', 'secret_key': 'fake-secret', 'card_template_id': 'demo.schema'}, stop, accept)
    assert [(event.text, event.user, event.chat) for event in received] == [
        ('/status', 'staff', group), ('/pause', 'staff', group)]
    assert requests[-1][1]['fields']['openSpaceId'] == f'dtv1.card//IM_GROUP.{group}'
    assert json.loads(acks[1]['data'])['response']['userPrivateData']['cardParamMap']['result'] == '离线回执'
