"""Provider payloads, failure summaries and bounded image attachments."""
from __future__ import annotations

import base64
from hashlib import sha256
import hmac
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
import time
from urllib.parse import quote, urlencode
from urllib.request import Request
from uuid import uuid4


def classify_failure(error):
    message = str(error or '').lower()
    for category, labels in (
        ('体力不足', ('体力不足', '无体力')), ('御魂已满', ('御魂已满', '御魂满')),
        ('账号登录待验证', ('游戏要求登录验证', '游戏要求扫码登录')), ('账号被顶', ('账号被顶', '异地登录')),
        ('网络断开', ('断线', '断开', 'offline', 'daemon_hung')),
        ('导航超时', ('navigation', '导航')), ('画面卡死', ('stuck', '冻结', '卡死', 'frozen')),
        ('等待超时', ('timeout', 'timed out', '超时')),
    ):
        if any(label in message for label in labels):
            return category
    return '任务执行失败'


def _failure_directory(workspace, run_id):
    if not re.fullmatch(r'[\w.-]{1,128}', run_id or '') or run_id in ('.', '..'):
        return None
    runs = Path(workspace).resolve() / '.maaplus/runs'
    directory = runs / run_id / 'failures'
    if directory.is_dir() and directory.resolve().is_relative_to(runs):
        return directory
    return None


def failure_context(workspace, run_id, task):
    directory = _failure_directory(workspace, run_id)
    if directory is None:
        return {}, None
    from .navigation import Scene
    from .handlers.battle import Phase
    scenes = {value for scene in Scene for value in (scene.name, scene.value)}
    phases = set(Phase.__members__) | {
        'start', 'battle', 'cleanup', 'discover', 'settlement', 'select_location', 'check_deadline',
        'verify_candidate', 'confirm_placement', 'process_product', 'CHECK_MAIL', 'WAIT_CONFIRM', 'WAIT_REWARD',
        'RETURN_HOME', 'BOUNTY_LOCATION', 'BOUNTY_RETURN', 'NAVIGATE', 'SEARCH', 'SETUP', 'OPEN',
    }
    classes = {'INPUT_INEFFECTIVE', 'LOADING_OR_NETWORK', 'SCREEN_FROZEN_NO_INPUT', 'LOGIN_VERIFICATION_REQUIRED',
               'PHASE_LOOP_OSCILLATION', 'UNRECOGNIZED_SCENE_OR_POPUP'}
    reports = sorted(directory.glob('*/summary.json'), reverse=True)
    for path in reports:
        try:
            if not path.resolve().is_relative_to(directory) or path.stat().st_size > 512 * 1024:
                continue
            data = json.loads(path.read_text(encoding='utf8'))
            if not isinstance(data, dict) or data.get('run_id') != run_id or data.get('task') != task:
                continue
            return {key: value for key, source, allowed in (
                ('scene', 'scene', scenes), ('phase', 'phase', phases), ('stuck_class', 'classification', classes))
                if isinstance(value := data.get(source), str) and (value in allowed or
                    key == 'phase' and re.fullmatch(r'[a-z][a-z0-9_]{0,40}\.[A-Z][A-Z_0-9]{0,32}', value)
                    and value.partition('.')[2] in phases)}, path.parent
        except (OSError, ValueError):
            continue
    return {}, None


def failure_image(workspace, run_id, report=None):
    from PIL import Image
    directory = _failure_directory(workspace, run_id)
    if directory is None:
        return b''
    if report is not None and not report.resolve().is_relative_to(directory):
        return b''
    # With multiple task reports require an exact association, especially for cut-in tasks.
    if report is None and len(list(directory.glob('*/summary.json'))) > 1:
        return b''
    frames = sorted(p for p in ((report or directory).glob('images/*last-frame*' if report else '*/images/*last-frame*'))
                    if p.suffix.lower() in ('.png', '.jpg', '.webp') and p.resolve().is_relative_to(directory))
    if not frames:
        return b''
    try:
        with Image.open(frames[-1]) as src:
            if src.width * src.height > 8_000_000:
                return b''
            frame = src.convert('RGB')
        frame.thumbnail((1024, 576))
        for quality in (76, 60, 40):
            buf = BytesIO()
            frame.save(buf, format='JPEG', quality=quality)
            if buf.tell() <= 200 * 1024:
                return buf.getvalue()
    except (ValueError, OSError):
        pass
    return b''


def multipart(fields, image, *, image_field='photo'):
    boundary = 'yys-' + uuid4().hex
    body = bytearray()
    for key, value in fields.items():
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
    if image:
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{image_field}"; filename="frame.jpg"\r\n'
                    'Content-Type: image/jpeg\r\n\r\n'.encode())
        body.extend(image + b'\r\n')
    body.extend(f'--{boundary}--\r\n'.encode())
    return bytes(body), f'multipart/form-data; boundary={boundary}'


def rich_html(content, image):
    body = '<p>' + escape(content).replace('\n', '<br>') + '</p>'
    if image:
        body += '<img alt="失败终帧" src="data:image/jpeg;base64,' + base64.b64encode(image).decode() + '">'
    return body


def provider_request(config, title, content, notice=None, image=b'', *, timestamp=None):
    timestamp = int(time.time()) if timestamp is None else timestamp
    token = quote(config.token, safe='')
    provider = config.provider
    if provider == 'telegram':
        api = 'sendPhoto' if image else 'sendMessage'
        url = f'https://api.telegram.org/bot{quote(config.token, safe=":")}/{api}'
        if image:
            body, kind = multipart({'chat_id': config.uid, 'caption': content[:1024]}, image)
            return Request(url, data=body, headers={'Content-Type': kind})
        payload = {'chat_id': config.uid, 'text': content[:4096]}
    elif provider == 'feishu':
        url = 'https://open.feishu.cn/open-apis/bot/v2/hook/' + token
        payload = {'msg_type': 'interactive', 'card': {'header': {'title': {'tag': 'plain_text', 'content': title}},
                   'elements': [{'tag': 'div', 'text': {'tag': 'plain_text', 'content': content}}]}}
        if config.signing_secret:
            key = f'{timestamp}\n{config.signing_secret}'.encode()
            payload.update(timestamp=str(timestamp), sign=base64.b64encode(hmac.new(key, b'', sha256).digest()).decode())
    elif provider == 'dingtalk':
        query = {'access_token': config.token}
        if config.signing_secret:
            stamp = str(timestamp * 1000)
            signed = hmac.new(config.signing_secret.encode(), f'{stamp}\n{config.signing_secret}'.encode(), sha256)
            query.update(timestamp=stamp, sign=base64.b64encode(signed.digest()).decode())
        url = 'https://oapi.dingtalk.com/robot/send?' + urlencode(query)
        payload = {'msgtype': 'markdown', 'markdown': {'title': title, 'text': content.replace('\n', '\n\n')}}
    elif provider == 'bark':
        url = 'https://api.day.app/push'
        payload = {'device_key': config.token, 'title': title, 'body': content,
                   'group': (notice.device_name if notice else '') or 'YYS-MaaPlus',
                   'level': 'timeSensitive' if notice and notice.severity != 'INFO' else 'active'}
    else:
        raise ValueError('未知推送渠道')
    return Request(url, data=json.dumps(payload, ensure_ascii=False).encode(),
                   headers={'Content-Type': 'application/json'})
