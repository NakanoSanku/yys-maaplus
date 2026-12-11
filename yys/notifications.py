"""Task-result push transport and queued delivery shared by the CLI and console."""
from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime
import base64
from http.client import HTTPException
import json
import logging
from pathlib import Path
import socket
from threading import BoundedSemaphore, Event, RLock, Timer
from time import monotonic
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import vault, webhook_transport
from .atomic_io import atomic_write_text
from .notification_channels import (
    classify_failure as classify_failure, failure_context, failure_image, multipart, provider_request, rich_html,
)
from .notification_models import (
    DEFAULT_WEBHOOK_TEMPLATE as DEFAULT_WEBHOOK_TEMPLATE, PROVIDERS, SEVERITIES as SEVERITIES,
    LockedPushVault, PushConfig, PushError, QuietHours as QuietHours, TaskNotice,
    _updated_config, _webhook_origin, _webhook_url as _webhook_url,
    missing_barrier_card_types as missing_barrier_card_types,
    quiet_hours_suppress, render_webhook,
)


RETRY_DELAYS = (5, 30, 120)
FAULT_WINDOW_S = 15 * 60
_FIXED_ENDPOINTS = {
    'wxpusher': ('https://wxpusher.zjiecode.com/api/send/message', 1000),
    'pushplus': ('https://www.pushplus.plus/send', 200),
}
SEND_TIMEOUT = 8
RESPONSE_LIMIT = 64 * 1024
PENDING_LIMIT = 32
_LOGGER = logging.getLogger(__name__)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Credentials are for the configured endpoint only.
        return None


def _post_json(url: str, payload: dict) -> dict:
    request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                      headers={'Content-Type': 'application/json', 'Accept': 'application/json'}, method='POST')
    return _send_json_request(request)


def _send_json_request(request):
    try:
        with build_opener(_NoRedirect()).open(request, timeout=SEND_TIMEOUT) as response:
            raw = response.read(RESPONSE_LIMIT + 1)
    except HTTPError as error:
        error.close()
        raise PushError(f'推送接口返回 HTTP {error.code}', retryable=error.code == 429 or error.code >= 500) from None
    except (OSError, HTTPException) as error:
        reason = error.reason if isinstance(error, URLError) else error
        message = '推送请求超时，受理状态未知' if isinstance(reason, TimeoutError) else '无法连接推送服务或确认响应'
        raise PushError(message, outcome_unknown=True, retryable=isinstance(reason, ConnectionRefusedError)) from None

    if len(raw) > RESPONSE_LIMIT:
        raise PushError('推送接口返回内容过大')
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise PushError('推送接口返回了无法识别的内容') from None
    if not isinstance(result, dict):
        raise PushError('推送接口返回了无法识别的内容')
    return result


def _require_accepted(code, expected: int) -> None:
    if type(code) is not int or code != expected:
        detail = f'（状态码 {code}）' if type(code) is int and abs(code) < 100_000 else ''
        raise PushError(f'推送服务未受理{detail}')


def _send_webhook(config: PushConfig, values: dict[str, str]) -> None:
    url = config.url
    if url is None:
        raise PushError('请填写 Webhook 地址')
    parts = urlsplit(url)
    origin = _webhook_origin(parts)
    try:
        rendered = render_webhook(config, values)
        if config.method == 'GET':
            query = '&'.join(filter(None, (parts.query, rendered)))
            request = Request(parts._replace(query=query).geturl(), headers=config.headers, method='GET')
        elif config.content_type == 'multipart/form-data':
            payload, content_type = multipart({'message': rendered}, base64.b64decode(values['image_base64']),
                                               image_field='image')
            request = Request(url, data=payload, headers=config.headers, method='POST')
            request.add_header('Content-Type', content_type)
        else:
            request = Request(url, data=rendered.encode('utf-8'), headers=config.headers, method='POST')
            request.add_header('Content-Type', config.content_type)
        status = webhook_transport.send(request, timeout=SEND_TIMEOUT, allow_private=config.allow_private_webhook)
    except HTTPError as error:
        status = error.code
        error.close()
    except webhook_transport.WebhookAddressError as error:
        raise PushError(f'{error}（{origin}）') from None
    except (OSError, HTTPException, ValueError) as error:
        reason = error.reason if isinstance(error, URLError) else error
        message = '推送请求超时，受理状态未知' if isinstance(reason, TimeoutError) else '无法连接推送服务或确认响应'
        retryable = isinstance(reason, (ConnectionError, TimeoutError, socket.gaierror))
        raise PushError(f'{message}（{origin}）', outcome_unknown=True, retryable=retryable) from None
    if not 200 <= status < 300:
        raise PushError(f'推送接口返回 HTTP {status}（{origin}）', retryable=status == 429 or status >= 500)


def send_push(config: PushConfig, title: str, content: str, *, notice: TaskNotice | None = None, image=b'') -> None:
    config.require_credentials()
    if config.provider in ('feishu', 'dingtalk', 'telegram', 'bark'):
        request = provider_request(config, title, content, notice, image)
        result = _send_json_request(request)
        if config.provider == 'telegram':
            if result.get('ok') is not True:
                raise PushError('Telegram 未受理消息')
        else:
            field, code = {'feishu': ('code', 0), 'dingtalk': ('errcode', 0), 'bark': ('code', 200)}[config.provider]
            _require_accepted(result.get(field), code)
        return
    if config.provider == 'webhook':
        _send_webhook(config, {
            'title': title, 'content': content, 'status': notice.status if notice else 'test',
            'task': notice.task_name if notice else '', 'device': notice.device_name if notice else '',
            'time': notice.finished_at if notice else datetime.now().astimezone().isoformat(timespec='seconds'),
            'error_category': notice.error_category if notice else '', 'stuck_class': notice.stuck_class if notice else '',
            'scene': notice.scene if notice else '', 'phase': notice.phase if notice else '',
            'severity': notice.severity if notice else 'INFO', 'image_base64': base64.b64encode(image).decode(),
        })
        return
    url, accepted_code = _FIXED_ENDPOINTS[config.provider]
    payload: dict[str, str | int | list[str]]
    if config.provider == 'wxpusher':
        payload = {'appToken': config.token, 'uids': [config.uid],
                   'summary': title[:100], 'content': content, 'contentType': 1}
    else:
        payload = {'token': config.token, 'title': title, 'content': content, 'template': 'txt', 'channel': 'wechat'}
    if image:
        payload['content'] = rich_html(content, image)
        if config.provider == 'wxpusher':
            payload['contentType'] = 2
        else:
            payload['template'] = 'html'
    result = _post_json(url, payload)
    _require_accepted(result.get('code'), accepted_code)
    if config.provider == 'wxpusher':
        recipients = result.get('data')
        if not isinstance(recipients, list) or len(recipients) != 1 or not isinstance(recipients[0], dict):
            raise PushError('WxPusher 未返回接收人的受理状态')
        _require_accepted(recipients[0].get('code'), accepted_code)


def _test_image():
    from io import BytesIO

    from PIL import Image, ImageDraw

    with Image.new('RGB', (320, 100), '#25344d') as image:
        ImageDraw.Draw(image).text((18, 42), 'YYS-MaaPlus notification test', fill='white')
        output = BytesIO()
        image.save(output, format='JPEG', quality=85)
        return output.getvalue()


@dataclass
class _Delivery:
    config: PushConfig
    notice: TaskNotice
    on_error: Callable[[str], None]
    before_send: Callable[[], bool] | None
    result: Future = field(default_factory=Future)
    image: bytes = b''
    remaining: int = 0
    outcomes: list = field(default_factory=list)
    lock: RLock = field(default_factory=RLock)

    def finish(self, status):
        with self.lock:
            if not self.result.done():
                self.result.set_result(status)

    def target_finished(self, status):
        with self.lock:
            if self.result.done():
                return
            self.outcomes.append(status)
            self.remaining -= 1
            if not self.remaining:
                for outcome in ('unknown', 'failed', 'sent', 'skipped'):
                    if outcome in self.outcomes:
                        self.finish(outcome)
                        break


class PushNotifications:
    """Store local settings and deliver each selected outcome off the task thread."""

    def __init__(self, workspace: Path, *, on_quiet_drop: Callable[[TaskNotice, str], None] | None = None) -> None:
        self.workspace = Path(workspace)
        self.path = self.workspace / '.maaplus/notifications.json'
        self._closing = Event()
        self.lan_base_url = ''
        self._faults = {}
        self._fault_lock = RLock()
        self._on_quiet_drop = on_quiet_drop
        self._settings_lock = RLock()
        self._dispatch_lock = RLock()
        self._retry_timers = {}
        self._cached_config: tuple[tuple[int, ...], PushConfig] | None = None
        self._slots = BoundedSemaphore(PENDING_LIMIT)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='yys-push')

    def _load(self) -> PushConfig:
        with self._settings_lock:
            try:
                stat = self.path.stat()
                version = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
                if self._cached_config is not None and self._cached_config[0] == version:
                    return self._cached_config[1]
                if stat.st_size > 4 * 1024**2:
                    raise ValueError('推送设置过大')
                raw, protected = vault.unwrap(json.loads(self.path.read_text(encoding='utf-8')))
                config = PushConfig(**raw)
                if not protected and vault.available() and vault.has_credentials(config.storage_values()):
                    self._write(config)
            except FileNotFoundError:
                self._cached_config = None
                return PushConfig()
            except vault.VaultLocked as error:
                self._cached_config = None
                raise LockedPushVault(vault.LOCKED_MESSAGE) from error
            except (OSError, TypeError, ValueError, RecursionError):
                self._cached_config = None
                raise PushError('无法读取消息推送配置，请检查 .maaplus/notifications.json') from None
            self._cached_config = version, config
            return config

    def view(self) -> dict:
        try:
            config = self._load()
        except LockedPushVault:
            return {**PushConfig().public_view(), 'vault_locked': True, 'vault_warning': vault.LOCKED_MESSAGE}
        result = config.public_view()
        if not vault.available() and vault.has_credentials(config.storage_values()):
            result['vault_warning'] = '当前系统不提供 Windows DPAPI，通知凭证存储在本机配置文件。'
        return result

    @contextmanager
    def locked_settings(self):
        with self._settings_lock:
            yield

    def config_snapshot(self) -> PushConfig:
        return self._load()

    def save(self, changes: dict) -> dict:
        with self._settings_lock:
            changes = dict(changes)
            reset = changes.pop('reset_vault', False)
            if type(reset) is not bool:
                raise ValueError('密钥重置必须明确确认')
            try:
                current = self._load()
            except LockedPushVault:
                if not reset:
                    raise
                current = PushConfig()
            config = _updated_config(current, changes)
            self._write(config)
            self._cached_config = None
        return self.view()

    @staticmethod
    def storage_document(config):
        return vault.wrap(config.storage_values())

    def _write(self, config: PushConfig) -> None:
        try:
            atomic_write_text(self.path, json.dumps(self.storage_document(config), ensure_ascii=False, indent=2) + '\n')
        except (OSError, ValueError):
            raise PushError('无法保存消息推送设置') from None

    def test(self, *, channel: str | None = None, image: bool = False) -> dict:
        if type(image) is not bool or (channel is not None and (not isinstance(channel, str) or not channel)):
            raise ValueError('测试渠道或图片选项无效')
        config = self._load()
        if channel is not None:
            if channel not in config.channels:
                raise ValueError('找不到测试渠道')
            targets = [PushConfig(**config.channels[channel])]
        else:
            targets = [target for _name, target in self._targets(config) if not config.channels or target.enabled]
        if not targets:
            raise ValueError('没有已启用的推送渠道')
        sample = _test_image() if image else b''
        message = ('YYS-MaaPlus · 推送测试', '这是一条测试消息，用于确认任务结果通知的接收渠道。')
        for target in targets:
            if sample:
                send_push(target, *message, image=sample)
            else:
                send_push(target, *message)
        return {'accepted': True, 'provider': targets[0].provider,
                **({'channel': channel} if channel is not None else {})}

    @staticmethod
    def _targets(config):
        if not config.channels:
            return [('', config)]
        return [(name, PushConfig(**options)) for name, options in config.channels.items()]

    def destination_for(self, notice: TaskNotice) -> str:
        config = self._load()
        if not config.includes(notice) or self._quiet_drop(config, notice):
            return ''
        return config.delivery_key()

    def _quiet_drop(self, config: PushConfig, notice: TaskNotice) -> bool:
        if notice.task_key == 'daily_digest':
            return False
        hours = config.quiet_hours
        if hours is None or not hours.enabled:
            return False
        try:
            timestamp = notice.finished_at
            if timestamp.endswith('Z'):
                timestamp = timestamp[:-1] + '+00:00'
            finished = datetime.fromisoformat(timestamp)
            if finished.tzinfo is not None:
                finished = finished.astimezone()
        except (AttributeError, ValueError, OverflowError, OSError):
            return False
        if not quiet_hours_suppress(hours, notice.status, finished):
            return False
        message = '消息推送已跳过 · 任务在免打扰时段内完成'
        if self._on_quiet_drop:
            self._on_quiet_drop(notice, message)
        else:
            _LOGGER.info(message)
        return True

    def _fold_failure(self, config, notice, on_error):
        if notice.status != 'failed' or not notice.error_category or notice.occurrences != 1:
            return False
        key = (config.delivery_key(), notice.device_id, notice.task_key, notice.error_category)
        with self._fault_lock:
            clock = monotonic()
            for old, record in list(self._faults.items()):
                if clock >= record['until'] and record['timer'] is None:
                    self._faults.pop(old)
            record = self._faults.get(key)
            if record is None:
                if len(self._faults) < 512:
                    self._faults[key] = {'until': clock + FAULT_WINDOW_S, 'timer': None, 'count': 1,
                                         'notice': notice, 'on_error': on_error}
                return False
            record['count'] += 1
            record['notice'] = notice
            if record['timer'] is None:
                timer = Timer(max(0, record['until'] - clock), self._publish_summary, (key,))
                timer.daemon = True
                record['timer'] = timer
                timer.start()
            return True

    def _publish_summary(self, key):
        with self._fault_lock:
            record = self._faults.pop(key, None)
        if record is not None and record['count'] > 1:
            notice = replace(record['notice'], occurrences=record['count'])
            self.publish(notice, record['on_error'], destination=key[0])

    def publish(
        self, notice: TaskNotice, on_error: Callable[[str], None], *,
        destination: str | None = None,
        before_send: Callable[[], bool] | None = None,
        on_settled: Callable[[str], None] | None = None,
    ) -> bool:
        """Return False if the bounded queue could not accept the notice yet."""
        stock_shortage = notice.status == 'skipped' and notice.missing_card_types
        if notice.status not in ('done', 'failed', 'maintenance_wait', 'runtime_limit') and not stock_shortage:
            if on_settled:
                on_settled('skipped')
            return True
        try:
            config = self._load()
        except PushError as error:
            on_error(str(error))
            if on_settled:
                on_settled('failed')
            return True
        if (not config.includes(notice) or (destination is not None and destination != config.delivery_key())
                or self._quiet_drop(config, notice)):
            if on_settled:
                on_settled('skipped')
            return True
        if not self._slots.acquire(blocking=False):
            if destination is None:
                on_error('推送队列已满')
            return False
        if self._fold_failure(config, notice, on_error):
            self._slots.release()
            if on_settled:
                on_settled('skipped')
            return True
        delivery = _Delivery(config, notice, on_error, before_send)

        def settled(future):
            self._slots.release()
            if on_settled:
                on_settled(future.result())

        delivery.result.add_done_callback(settled)
        accepted = not self._closing.is_set() and self._submit(delivery, self._deliver)
        if not accepted:
            delivery.finish('pending')
        return accepted

    def _submit(self, delivery, fn, *args):
        try:
            future = self._executor.submit(fn, delivery, *args)
        except RuntimeError:
            return False

        def complete(job):
            if job.cancelled():
                delivery.finish('pending')
                return
            try:
                job.result()
            except BaseException as error:
                _LOGGER.error('消息推送执行异常（%s）', type(error).__name__)
                try:
                    delivery.on_error(f'{PROVIDERS[delivery.config.provider]} · 推送发送异常')
                finally:
                    delivery.finish('failed')

        future.add_done_callback(complete)
        return True

    def _retry(self, delay, delivery, name, attempt):
        with self._dispatch_lock:
            if self._closing.is_set():
                return False
            def enqueue():
                with self._dispatch_lock:
                    pending = self._retry_timers.pop(timer, None)
                if pending and not self._submit(delivery, self._send_attempt, name, attempt):
                    delivery.finish('pending')
            timer = Timer(delay, enqueue)
            timer.daemon = True
            self._retry_timers[timer] = delivery, name, attempt
            timer.start()
            return True

    @staticmethod
    def _same_destination(current, config):
        # Re-evaluate quiet hours against the queued completion time.
        return current.delivery_key() == config.delivery_key()

    def _deliver(self, delivery):
        config, notice = delivery.config, delivery.notice
        current = self._load()
        if not self._same_destination(current, config) or self._quiet_drop(current, notice):
            delivery.finish('skipped')
            return
        targets = [name for name, target in self._targets(current)
                   if target.includes(notice) and (target is current or not self._quiet_drop(target, notice))]
        if not targets or (delivery.before_send and not delivery.before_send()):
            delivery.finish('pending' if targets else 'skipped')
            return
        if notice.status == 'failed':
            fields, report = failure_context(self.workspace, notice.run_id, notice.task_name)
            delivery.notice = replace(notice, **fields)
            if notice.error_category != '账号登录待验证' or notice.login_verification_image is True:
                delivery.image = failure_image(self.workspace, notice.run_id, report)
        delivery.remaining = len(targets)
        for name in targets:
            self._send_attempt(delivery, name, 0)

    def _send_attempt(self, delivery, name, attempt):
        if delivery.result.done():
            return
        config, notice = delivery.config, delivery.notice
        target = config
        try:
            current = self._load()
            if not self._same_destination(current, config):
                delivery.target_finished('skipped')
                return
            target = PushConfig(**current.channels[name]) if name else current
            if not target.includes(notice) or (attempt and self._quiet_drop(target, notice)):
                delivery.target_finished('skipped')
                return
            if ((current.lan_deep_links or target.lan_deep_links) and self.lan_base_url and notice.device_id):
                suffix = '/#/device/' + quote(notice.device_id, safe='') + '?' + urlencode({'run': notice.run_id})
                notice = replace(notice, deep_link=self.lan_base_url + suffix)
            send_push(target, *notice.message(), notice=notice, **({'image': delivery.image} if delivery.image else {}))
        except PushError as error:
            if error.retryable and attempt < len(RETRY_DELAYS):
                delay = RETRY_DELAYS[attempt]
                if delay == 0:
                    self._send_attempt(delivery, name, attempt + 1)
                    return
                if self._retry(delay, delivery, name, attempt + 1):
                    return
            delivery.on_error(f'{PROVIDERS[target.provider]} · {error}')
            delivery.target_finished('unknown' if error.outcome_unknown else 'failed')
        else:
            delivery.target_finished('sent')

    def close(self, *, flush: bool = False) -> None:
        with self._fault_lock:
            pending = tuple(self._faults)
            for key in pending:
                if timer := self._faults[key]['timer']:
                    timer.cancel()
        if flush:
            for key in pending:
                self._publish_summary(key)
        else:
            with self._fault_lock:
                self._faults.clear()
        with self._dispatch_lock:
            self._closing.set()
            pending = list(self._retry_timers.items())
            self._retry_timers.clear()
        for timer, (delivery, name, attempt) in pending:
            timer.cancel()
            if not flush or not self._submit(delivery, self._send_attempt, name, attempt):
                delivery.finish('pending')
        self._executor.shutdown(wait=flush, cancel_futures=not flush)
