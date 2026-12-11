"""Outbound Telegram, Feishu and DingTalk adapters for the local command dispatcher."""

import asyncio
from contextlib import suppress
from io import BytesIO
import json
import logging
import time
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

from .remote_bot import Inbound


_CONTROLS = (('刷新状态', '/status'), ('暂停', '/pause'), ('继续', '/resume'))
_MAX_PAYLOAD = 2 * 1024**2


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _http_json(url, *, fields=None, files=None, timeout=8, headers=None):
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json', **(headers or {})}
    if files:
        boundary = uuid4().hex
        segments = []
        for key, value in (fields or {}).items():
            segments.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'.encode()
                            + str(value).encode() + b'\r\n')
        for key, (filename, mime, value) in files.items():
            segments.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"; filename="{filename}"'
                            f'\r\nContent-Type: {mime}\r\n\r\n'.encode() + value + b'\r\n')
        data = b''.join([*segments, f'--{boundary}--\r\n'.encode()])
        headers['Content-Type'] = 'multipart/form-data; boundary=' + boundary
    else:
        data = json.dumps(fields or {}, ensure_ascii=False, allow_nan=False).encode()
    request = Request(url, data=data, headers=headers, method='POST')
    with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=timeout) as response:
        payload = response.read(_MAX_PAYLOAD + 1)
    if len(payload) > _MAX_PAYLOAD:
        raise ValueError('聊天平台响应超过限制')
    parsed = json.loads(payload)
    if not isinstance(parsed, dict):
        raise ValueError('聊天平台响应格式无效')
    return parsed


def _fresh(timestamp, *, milliseconds=False):
    try:
        age = time.time() - int(timestamp) / (1000 if milliseconds else 1)
        return -90 <= age <= 300
    except (ValueError, TypeError, OverflowError):
        return False


def _text(source, key):
    value = source.get(key) if isinstance(source, dict) else None
    return value if isinstance(value, str) else str(value) if type(value) is int else ''


def telegram_event(raw):
    query = raw.get('callback_query')
    if isinstance(query, dict):
        data = _text(query, 'data')
        message = query.get('message', {})
        if not data.startswith('yys:') or not isinstance(message, dict):
            return None
        sender, chat = query.get('from', {}), message.get('chat', {})
        text, callback = data[4:], _text(query, 'id')
    else:
        message = raw.get('message')
        if not isinstance(message, dict) or not _fresh(message.get('date')):
            return None
        sender, chat = message.get('from', {}), message.get('chat', {})
        text, callback = _text(message, 'text'), ''
    user, target = _text(sender, 'id'), _text(chat, 'id')
    if not user or not target or not text:
        return None
    event = Inbound('telegram', user, target, _text(raw, 'update_id'), text, _text(chat, 'type') == 'private')
    return event, callback


def telegram(config, stop, accept):
    origin = 'https://api.telegram.org/bot' + config['token'] + '/'

    def call(method, fields, *, timeout=8):
        result = _http_json(origin + method, fields=fields, timeout=timeout)
        if result.get('ok') is not True:
            raise ValueError('Telegram 操作失败')
        return result.get('result')

    def respond(chat, reply):
        if reply.image:
            result = _http_json(origin + 'sendPhoto', fields={'chat_id': chat, 'caption': reply.text[:900]},
                                files={'photo': ('device.jpg', 'image/jpeg', reply.image)})
            if result.get('ok') is not True:
                raise ValueError('Telegram 无法发送截图')
            return
        fields = {'chat_id': chat, 'text': reply.text}
        if reply.controls:
            fields['reply_markup'] = {'inline_keyboard': [[{'text': label, 'callback_data': 'yys:' + command}
                                                          for label, command in _CONTROLS]]}
        call('sendMessage', fields)

    offset = 0
    while not stop.is_set():
        messages = call('getUpdates', {'offset': offset, 'timeout': 10, 'limit': 30,
                                       'allowed_updates': ['message', 'callback_query']}, timeout=14)
        if not isinstance(messages, list) or len(messages) > 30:
            raise ValueError('Telegram 响应格式无效')
        for raw in messages:
            if stop.is_set():
                return
            if not isinstance(raw, dict) or type(raw.get('update_id')) is not int:
                continue
            offset = max(offset, raw['update_id'] + 1)
            if parsed := telegram_event(raw):
                event, callback = parsed
                accept(event, lambda reply, target=event.chat: respond(target, reply))
                if callback:
                    with suppress(OSError, ValueError):
                        call('answerCallbackQuery', {'callback_query_id': callback}, timeout=3)


def feishu_event(data, *, card=False):
    header = getattr(data, 'header', None)
    event = getattr(data, 'event', None)
    if header is None or event is None:
        return None
    if card:
        action = getattr(getattr(event, 'action', None), 'value', None)
        operator = getattr(event, 'operator', None)
        target = getattr(getattr(event, 'context', None), 'open_chat_id', '') or ''
        text = _text(action, 'command')
        private = False
    else:
        message = getattr(event, 'message', None)
        sender = getattr(event, 'sender', None)
        if (not message or not sender or sender.sender_type != 'user'
                or message.message_type != 'text' or not _fresh(message.create_time, milliseconds=True)
                or len(message.content or '') > 3000):
            return None
        try:
            text = _text(json.loads(message.content), 'text')
        except (ValueError, TypeError, RecursionError):
            return None
        for mention in message.mentions or ():
            if mention.key and text.startswith(mention.key + ' '):
                text = text[len(mention.key) + 1:].lstrip()
        operator = sender.sender_id
        target = message.chat_id or ''
        private = message.chat_type == 'p2p'
    user = getattr(operator, 'open_id', None) or getattr(operator, 'user_id', None) or ''
    if user and target and text:
        return Inbound('feishu', user, target, header.event_id or '', text, private)
    return None


def feishu(config, stop, accept):
    import lark_oapi as lark
    from lark_oapi.api.im.v1 import CreateImageRequest, CreateImageRequestBody, CreateMessageRequest, CreateMessageRequestBody
    from lark_oapi.event.callback.model.p2_card_action_trigger import P2CardActionTriggerResponse
    from lark_oapi.ws import client as sdk

    api = (lark.Client.builder().app_id(config['app_id']).app_secret(config['secret_key'])
           .domain(lark.FEISHU_DOMAIN).log_level(lark.LogLevel.ERROR).timeout(6).build())

    def send(chat, reply):
        kind, content = 'text', {'text': reply.text}
        if reply.image:
            uploaded = api.im.v1.image.create(CreateImageRequest.builder().request_body(
                CreateImageRequestBody.builder().image_type('message').image(BytesIO(reply.image)).build()).build())
            if not uploaded.success() or not uploaded.data or not uploaded.data.image_key:
                raise ValueError('飞书图片上传失败')
            kind, content = 'image', {'image_key': uploaded.data.image_key}
        elif reply.controls:
            kind, content = 'interactive', {'elements': [
                {'tag': 'div', 'text': {'tag': 'plain_text', 'content': reply.text}},
                {'tag': 'action', 'actions': [{'tag': 'button', 'text': {'tag': 'plain_text', 'content': label},
                                               'value': {'command': command}} for label, command in _CONTROLS]},
            ]}
        response = api.im.v1.message.create(CreateMessageRequest.builder().receive_id_type('chat_id').request_body(
            CreateMessageRequestBody.builder().receive_id(chat).msg_type(kind)
            .content(json.dumps(content, ensure_ascii=False)).build()).build())
        if not response.success():
            raise ValueError('飞书消息发送失败')

    def handle(data):
        if incoming := feishu_event(data):
            accept(incoming, lambda reply: send(incoming.chat, reply))

    def card(data):
        if incoming := feishu_event(data, card=True):
            accept(incoming, lambda reply: send(incoming.chat, reply))
        return P2CardActionTriggerResponse()

    events = (lark.EventDispatcherHandler.builder(config.get('signing_secret', ''),
                                                   config.get('verification_token', ''), lark.LogLevel.ERROR)
              .register_p2_im_message_receive_v1(handle).register_p2_card_action_trigger(card).build())

    class FeishuBotConnection(lark.ws.Client):
        def _get_conn_url(self):
            # The SDK discovery request has no timeout. Keep the control-panel lifecycle bounded.
            reply = _http_json(lark.FEISHU_DOMAIN + sdk.GEN_ENDPOINT_URI,
                               headers={'locale': 'zh', 'User-Agent': self._user_agent},
                               fields={'AppID': config['app_id'], 'AppSecret': config['secret_key']})
            response = sdk.JSON.unmarshal(json.dumps(reply), sdk.EndpointResp)
            if response.code != sdk.OK or response.data is None:
                raise OSError('飞书无法建立应用连接')
            url = urlsplit(response.data.URL)
            if (url.scheme != 'wss' or not url.hostname or not url.hostname.endswith('.feishu.cn')
                    or url.port not in (None, 443) or url.username is not None or url.password is not None):
                raise ValueError('飞书长连接地址无效')
            if response.data.ClientConfig is not None:
                self._configure(response.data.ClientConfig)
            return response.data.URL

        async def _receive_message_loop(self):
            # The supervisor owns retry timing, including configuration changes during a disconnect.
            with suppress(Exception):
                await super()._receive_message_loop()

    previous_loop, previous_disabled = sdk.loop, sdk.logger.disabled
    loop = asyncio.new_event_loop()
    sdk.loop, sdk.logger.disabled = loop, True
    try:
        async def run():
            client = FeishuBotConnection(config['app_id'], config['secret_key'], event_handler=events,
                                         log_level=lark.LogLevel.ERROR, auto_reconnect=False)
            await client._connect()
            ping = asyncio.create_task(client._ping_loop())
            try:
                while not stop.is_set() and client._conn is not None:
                    await asyncio.sleep(.2)
            finally:
                ping.cancel()
                await client._disconnect()
        try:
            loop.run_until_complete(run())
        except Exception as error:
            raise OSError('飞书长连接断开') from error
    finally:
        tasks = asyncio.all_tasks(loop)
        for task in tasks:
            task.cancel()
        if tasks:
            loop.run_until_complete(asyncio.gather(*tasks, return_exceptions=True))
        loop.close()
        sdk.loop, sdk.logger.disabled = previous_loop, previous_disabled


def dingtalk_event(data, *, card=False, event_id=''):
    if not isinstance(data, dict):
        return None
    private = False
    if card:
        content = data.get('content')
        if isinstance(content, str) and len(content) <= 4000:
            try:
                content = json.loads(content)
            except (ValueError, RecursionError):
                return None
        fields = content.get('cardPrivateData') if isinstance(content, dict) else None
        text = _text(fields.get('params'), 'command') if isinstance(fields, dict) else ''
        actor = _text(data, 'userId')
        space = _text(data, 'spaceId')
        kind, _, chat = space.removeprefix('dtv1.card//').partition('.')
        private = kind == 'IM_ROBOT' and chat == actor
        if not space.startswith('dtv1.card//') or (kind != 'IM_GROUP' and not private):
            return None
    else:
        if _text(data, 'msgtype') != 'text' or not _fresh(data.get('createAt'), milliseconds=True):
            return None
        text = _text(data.get('text'), 'content').strip()
        actor = _text(data, 'senderStaffId') or _text(data, 'senderId')
        private = _text(data, 'conversationType') == '1' and bool(_text(data, 'senderStaffId'))
        chat = actor if private else _text(data, 'conversationId')
    if actor and chat and text:
        return Inbound('dingtalk', actor, chat, _text(data, 'msgId') or event_id, text, private)
    return None


def _ding_hook(url):
    try:
        parsed = urlsplit(url)
        return (parsed.scheme == 'https' and parsed.hostname == 'oapi.dingtalk.com' and parsed.port in (None, 443)
                and not parsed.username and not parsed.password and not parsed.fragment and parsed.path == '/robot/sendBySession')
    except ValueError:
        return False


def dingtalk(config, stop, accept):
    import dingtalk_stream as sdk
    from dingtalk_stream.handlers import CallbackHandler
    import websockets
    from websockets.exceptions import WebSocketException

    bot_topic, card_topic = sdk.ChatbotMessage.TOPIC, CallbackHandler.TOPIC_CARD_CALLBACK
    silent = logging.getLogger('yys.dingtalk.sdk')
    silent.disabled = True
    client = sdk.DingTalkStreamClient(sdk.Credential(config['app_id'], config['secret_key']), logger=silent)

    def access_token():
        token = _http_json('https://api.dingtalk.com/v1.0/oauth2/accessToken', fields={
            'appKey': config['app_id'], 'appSecret': config['secret_key'],
        }).get('accessToken')
        if not isinstance(token, str) or not 1 <= len(token) <= 512 or any(ord(char) <= 32 for char in token):
            raise ValueError('钉钉账号凭据无法读取')
        return token

    def send_card(incoming, reply):
        space = 'IM_ROBOT' if incoming.private else 'IM_GROUP'
        delivery = 'imRobot' if incoming.private else 'imGroup'
        result = _http_json('https://api.dingtalk.com/v1.0/card/instances/createAndDeliver',
                            headers={'x-acs-dingtalk-access-token': access_token()}, fields={
            'cardTemplateId': config['card_template_id'], 'outTrackId': uuid4().hex, 'callbackType': 'STREAM',
            'openSpaceId': f'dtv1.card//{space}.{incoming.chat}',
            'cardData': {'cardParamMap': {'status': reply.text, 'result': ''}},
            f'{delivery}OpenSpaceModel': {'supportForward': False},
            f'{delivery}OpenDeliverModel': ({'spaceType': space} if incoming.private
                                           else {'robotCode': config['app_id']}),
        })
        details = result.get('result')
        shipments = details.get('deliverResults') if isinstance(details, dict) else None
        if result.get('success') is not True or not isinstance(shipments, list) or not any(
                isinstance(item, dict) and item.get('success') is True for item in shipments):
            raise ValueError('钉钉卡片投放失败')

    def respond(url, incoming, reply):
        if not _ding_hook(url):
            raise ValueError('钉钉会话回应地址无效')
        if reply.image:
            uploaded = _http_json('https://oapi.dingtalk.com/media/upload?access_token=' + quote(access_token(), safe=''),
                                  fields={'type': 'image'}, files={'media': ('device.jpg', 'image/jpeg', reply.image)})
            media = uploaded.get('media_id')
            if not isinstance(media, str) or not 1 <= len(media) <= 250 or any(char in media for char in '\r\n]()<> '):
                raise ValueError('钉钉图片上传失败')
            payload = {'msgtype': 'markdown', 'markdown': {'title': '设备实况', 'text': '![设备实况](' + media + ')'}}
        else:
            if reply.controls and config.get('card_template_id'):
                with suppress(OSError, ValueError):
                    send_card(incoming, reply)
                    return
            payload = {'msgtype': 'text', 'text': {'content': reply.text}}
        result = _http_json(url, fields=payload)
        if result.get('errcode', 0) != 0:
            raise ValueError('钉钉消息发送失败')

    class MessageHandler(CallbackHandler):
        async def process(self, message):
            if incoming := dingtalk_event(message.data, event_id=message.headers.message_id):
                hook = _text(message.data, 'sessionWebhook')
                if hook and _ding_hook(hook):
                    accept(incoming, lambda reply: respond(hook, incoming, reply))
            return sdk.AckMessage.STATUS_OK, 'OK'

    class CardHandler(CallbackHandler):
        async def process(self, message):
            incoming = dingtalk_event(message.data, card=True, event_id=message.headers.message_id)
            if not incoming or incoming.text not in {command for _, command in _CONTROLS}:
                return sdk.AckMessage.STATUS_OK, 'OK'
            loop = asyncio.get_running_loop()
            receipt = loop.create_future()

            def complete(reply):
                if not receipt.done():
                    receipt.set_result(reply.text[:1400])

            def respond_to_card(reply):
                with suppress(RuntimeError):
                    loop.call_soon_threadsafe(complete, reply)

            accept(incoming, respond_to_card)
            try:
                result = await asyncio.wait_for(receipt, timeout=1.5)
            except asyncio.TimeoutError:
                result = '已提交指令，可发送 /status 查看设备状态。'
            return sdk.AckMessage.STATUS_OK, {
                'cardUpdateOptions': {'updatePrivateDataByKey': True},
                'userPrivateData': {'cardParamMap': {'result': result}},
            }

    client.register_callback_handler(bot_topic, MessageHandler())
    client.register_callback_handler(card_topic, CardHandler())
    connection = _http_json(sdk.DingTalkStreamClient.OPEN_CONNECTION_API, fields={
        'clientId': config['app_id'], 'clientSecret': config['secret_key'], 'ua': 'yys-maaplus',
        'subscriptions': [{'type': 'CALLBACK', 'topic': bot_topic}, {'type': 'CALLBACK', 'topic': card_topic}],
    })
    endpoint = urlsplit(_text(connection, 'endpoint'))
    ticket = _text(connection, 'ticket')
    if (endpoint.scheme != 'wss' or not endpoint.hostname or not endpoint.hostname.endswith('.dingtalk.com')
            or endpoint.port not in (None, 443) or endpoint.username is not None or endpoint.password is not None
            or endpoint.query or endpoint.fragment or not 1 <= len(ticket) <= 4096):
        raise ValueError('钉钉长连接地址无效')

    async def run():
        try:
            async with websockets.connect(endpoint.geturl() + '?' + urlencode({'ticket': ticket}),
                                          max_size=_MAX_PAYLOAD, open_timeout=8, close_timeout=2, proxy=None) as conn:
                client.websocket = conn
                while not stop.is_set():
                    try:
                        raw = await asyncio.wait_for(conn.recv(), timeout=.5)
                    except asyncio.TimeoutError:
                        continue
                    body = json.loads(raw)
                    if isinstance(body, dict) and await client.route_message(body) == client.TAG_DISCONNECT:
                        return
        except (WebSocketException, OSError):
            raise OSError('钉钉 Stream 连接断开') from None
    asyncio.run(run())


CONNECTORS = {'telegram': telegram, 'feishu': feishu, 'dingtalk': dingtalk}
