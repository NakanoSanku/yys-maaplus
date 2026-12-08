"""Task-result push notifications shared by the CLI and the console."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime
import hashlib
from http.client import HTTPException
import json
import logging
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import BoundedSemaphore, RLock
import time
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import SplitResult, parse_qsl, quote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .settings import BARRIER_CARD_TYPES


PROVIDERS = {'wxpusher': 'WxPusher', 'pushplus': 'pushplus', 'webhook': 'Webhook'}
_FIXED_ENDPOINTS = {
    'wxpusher': ('https://wxpusher.zjiecode.com/api/send/message', 1000),
    'pushplus': ('https://www.pushplus.plus/send', 200),
}
SEND_TIMEOUT = 8
RESPONSE_LIMIT = 64 * 1024
PENDING_LIMIT = 32
DEFAULT_WEBHOOK_TEMPLATE = '{"title": "{title}", "content": "{content}"}'
_WEBHOOK_FIELDS = ('url', 'method', 'content_type', 'headers', 'body_template')
_JSON_TYPE = 'application/json'
_FORM_TYPE = 'application/x-www-form-urlencoded'
_PLACEHOLDERS = ('title', 'content', 'status', 'task', 'device', 'time')
_PLACEHOLDER = re.compile(r'\{([\w.-]+)\}')
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_CLOCK_TIME = re.compile(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]')
_TASK_KEY = re.compile(r'[a-z][a-z0-9_]*')
_LOGGER = logging.getLogger(__name__)


class PushError(RuntimeError):
    """A diagnostic safe to show in the console or on stderr."""

    def __init__(self, message: str, *, outcome_unknown: bool = False) -> None:
        super().__init__(message)
        self.outcome_unknown = outcome_unknown


def _credential(value: str, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f'{label}必须是文本')
    value = value.strip()
    if len(value) > 512 or any(not char.isprintable() or char.isspace() for char in value):
        raise ValueError(f'{label}格式有误，请直接粘贴服务提供的值')
    return value


@dataclass(frozen=True)
class QuietHours:
    enabled: bool = False
    start: str = '23:00'
    end: str = '08:00'

    def __post_init__(self) -> None:
        if type(self.enabled) is not bool:
            raise ValueError('免打扰开关必须是布尔值')
        if any(not isinstance(value, str) or not _CLOCK_TIME.fullmatch(value) for value in (self.start, self.end)):
            raise ValueError('免打扰起止时间必须使用 HH:MM 格式')


def quiet_hours_suppress(quiet_hours: QuietHours, status: str, local_finished_at: datetime) -> bool:
    """Classify a notice using its completion time in the machine's local time zone."""
    if not quiet_hours.enabled or status != 'done':
        return False
    wall_time = local_finished_at.strftime('%H:%M')
    if quiet_hours.start <= quiet_hours.end:
        return quiet_hours.start <= wall_time < quiet_hours.end
    return wall_time >= quiet_hours.start or wall_time < quiet_hours.end


def _webhook_url(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError('请填写 Webhook 地址')
    value = value.strip()
    try:
        parts = urlsplit(value)
        host = (parts.hostname or '').encode('idna').decode('ascii')
        port = parts.port
        if (parts.scheme not in ('http', 'https') or not re.fullmatch(r'[a-zA-Z0-9_.:-]+', host)
                or parts.username is not None or '#' in value or '\\' in value
                or not re.fullmatch(r'(?:\[[^\]]+\]|[^:]+)(?::[0-9]+)?', parts.netloc)
                or port == 0 or any(char.isspace() or not char.isprintable() for char in value)):
            raise ValueError
        path = quote(parts.path, safe="/%:@!$&'()*+,;=-._~")
        query = quote(parts.query, safe="/?%:@!$&'()*+,;=-._~")
    except ValueError:
        raise ValueError('Webhook 地址必须是有效的 HTTP 或 HTTPS 地址，且不含账号、密码或片段') from None
    netloc = f'[{host}]' if ':' in host else host
    if port is not None:
        netloc += f':{port}'
    return urlunsplit((parts.scheme, netloc, path, query, ''))


def _webhook_origin(parts: SplitResult) -> str:
    host = parts.hostname or ''
    return f'{parts.scheme}://[{host}]' if ':' in host else f'{parts.scheme}://{host}'


def _validate_headers(headers: dict[str, str]) -> dict[str, str]:
    if not isinstance(headers, dict):
        raise ValueError('Webhook 请求头必须是键值对')
    result = {}
    for name, value in headers.items():
        if not isinstance(name, str) or not _HEADER_NAME.fullmatch(name) or not isinstance(value, str):
            raise ValueError('Webhook 请求头的名称或值格式有误')
        name = name.lower()
        if name in result or any(ord(char) < 32 or 127 <= ord(char) < 160 or ord(char) > 255 for char in value):
            raise ValueError('Webhook 请求头包含重复名称或不受支持的字符')
        result[name] = value.strip()
    return result


def _query_fields(template: str) -> list[tuple[str, str]]:
    try:
        return parse_qsl(template.removeprefix('?'), keep_blank_values=True,
                         strict_parsing=True, errors='strict')
    except ValueError:
        raise ValueError('Webhook 查询串或表单模板必须使用 key=value&key2=value2 格式') from None


def _reject_json_constant(_value: str) -> None:
    raise ValueError


def _check_template(config: PushConfig) -> None:
    template = config.body_template
    if not isinstance(template, str):
        raise ValueError('Webhook 消息模板必须是文本')
    try:
        template.encode('utf-8')
    except UnicodeError:
        raise ValueError('Webhook 消息模板包含无效字符') from None
    parts = [template]
    if config.method == 'GET' or config.content_type == _FORM_TYPE:
        parts.extend(part for pair in _query_fields(template) for part in pair)
    elif config.content_type == _JSON_TYPE:
        try:
            json.loads(template, parse_constant=_reject_json_constant)
        except (ValueError, RecursionError):
            raise ValueError('Webhook JSON 模板格式有误，请将占位符写在 JSON 字符串内') from None
    if any(name not in _PLACEHOLDERS for part in parts for name in _PLACEHOLDER.findall(part)):
        raise ValueError('Webhook 模板包含未知占位符，可用 title、content、status、task、device、time')


def render_webhook(config: PushConfig, values: dict[str, str]) -> str:
    def substitute(text: str) -> str:
        return _PLACEHOLDER.sub(lambda match: values[match[1]], text)

    if config.method == 'GET' or config.content_type == _FORM_TYPE:
        return urlencode([(substitute(name), substitute(value)) for name, value in _query_fields(config.body_template)])
    if config.content_type == _JSON_TYPE:
        return _PLACEHOLDER.sub(lambda match: json.dumps(values[match[1]], ensure_ascii=False)[1:-1],
                                config.body_template)
    return substitute(config.body_template)


@dataclass(frozen=True)
class PushConfig:
    enabled: bool = False
    provider: str = 'wxpusher'
    on_success: bool = True
    on_failure: bool = True
    uid: str = ''
    token: str = field(default='', repr=False)
    task_keys: tuple[str, ...] | None = None
    on_preview: bool = True
    quiet_hours: QuietHours | None = field(default=None, compare=False)
    url: str | None = field(default=None, repr=False)
    method: str = 'POST'
    content_type: str = _JSON_TYPE
    headers: dict[str, str] = field(default_factory=dict, repr=False)
    body_template: str = field(default=DEFAULT_WEBHOOK_TEMPLATE, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.provider, str) or self.provider not in PROVIDERS:
            raise ValueError('请选择 WxPusher、pushplus 或 Webhook')
        if any(type(value) is not bool for value in (self.enabled, self.on_success, self.on_failure, self.on_preview)):
            raise ValueError('推送开关必须是布尔值')
        if self.task_keys is not None:
            if not isinstance(self.task_keys, (list, tuple)) or any(
                not isinstance(key, str) or not _TASK_KEY.fullmatch(key) for key in self.task_keys
            ):
                raise ValueError('推送任务必须是任务标识列表')
            object.__setattr__(self, 'task_keys', tuple(sorted(set(self.task_keys))))
        object.__setattr__(self, 'token', _credential(self.token, 'Token') if self.provider != 'webhook' else '')
        object.__setattr__(self, 'uid', _credential(self.uid, '接收人 UID') if self.provider == 'wxpusher' else '')
        if isinstance(self.quiet_hours, dict):
            if self.quiet_hours.keys() - {'enabled', 'start', 'end'}:
                raise ValueError('免打扰设置中包含未知字段')
            object.__setattr__(self, 'quiet_hours', QuietHours(**self.quiet_hours))
        elif self.quiet_hours is not None and not isinstance(self.quiet_hours, QuietHours):
            raise ValueError('免打扰设置格式有误')
        if self.provider == 'webhook':
            if self.url is not None:
                object.__setattr__(self, 'url', _webhook_url(self.url))
            if self.method not in ('POST', 'GET'):
                raise ValueError('Webhook 请求方法必须是 POST 或 GET')
            if self.content_type not in (_JSON_TYPE, _FORM_TYPE, 'text/plain'):
                raise ValueError('Webhook 内容类型无效')
            object.__setattr__(self, 'headers', _validate_headers(self.headers))
            _check_template(self)
        if self.enabled:
            self.require_credentials()
            if not (self.on_success or self.on_failure):
                raise ValueError('至少选择一种任务结果')

    def require_credentials(self) -> None:
        if self.provider == 'webhook':
            if not self.url:
                raise ValueError('请填写 Webhook 地址')
            return
        if not self.token:
            raise ValueError('请先保存推送 Token')
        if self.provider == 'wxpusher':
            if not self.uid:
                raise ValueError('请填写 WxPusher 接收人 UID')
            if any(separator in self.uid for separator in ',，;；'):
                raise ValueError('请填写单个接收人 UID')

    def includes(self, notice: TaskNotice) -> bool:
        if not self.enabled or (self.task_keys is not None and notice.task_key not in self.task_keys):
            return False
        if notice.status == 'done':
            return self.on_success and (self.on_preview or not notice.previewed)
        if notice.status == 'failed':
            return self.on_failure
        return notice.status == 'skipped' and bool(notice.missing_card_types)

    def public_view(self) -> dict:
        values = self.storage_values()
        values['has_token'] = bool(values.pop('token'))
        values['task_keys'] = list(self.task_keys) if self.task_keys is not None else None
        values['on_preview'] = self.on_preview
        if self.provider == 'webhook':
            url = values.pop('url', None)
            values['url_origin'] = _webhook_origin(urlsplit(url)) if url else ''
            values['has_headers'] = bool(values.pop('headers'))
            values.setdefault('quiet_hours', asdict(QuietHours()))
        return values

    def storage_values(self) -> dict:
        values = asdict(self)
        # Preserve delivery keys already recorded in the completion journal.
        if self.task_keys is None:
            del values['task_keys']
        if self.on_preview:
            del values['on_preview']
        if self.quiet_hours is None:
            del values['quiet_hours']
        if self.provider != 'webhook':
            for key in _WEBHOOK_FIELDS:
                del values[key]
        elif self.url is None:
            del values['url']
        return values

    def delivery_key(self) -> str:
        values = self.storage_values()
        # Quiet hours also apply when resuming an already recorded delivery.
        values.pop('quiet_hours', None)
        return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class TaskNotice:
    task_name: str
    status: str
    finished_at: str
    completed: int | None = None
    target: int | None = None
    device_name: str = ''
    run_id: str = ''
    missing_card_types: tuple[str, ...] = ()
    reason: str = ''
    task_key: str = ''
    previewed: bool = False
    device_id: str = ''

    def message(self) -> tuple[str, str]:
        name = ' '.join(self.task_name.split())[:64]
        status = {'done': '已完成', 'failed': '失败', 'skipped': '所选卡种无库存'}[self.status]
        if self.previewed and self.status == 'done':
            name += '（仅预览）'
        lines = [f'{name} · {status}']
        if self.device_name:
            lines.append('设备 ' + ' '.join(self.device_name.split())[:80])
        if self.reason:
            lines.append(self.reason)
        if self.completed is not None and self.target and self.target > 0:
            lines.append(f'已确认进度 {self.completed}/{self.target}')
        elif self.completed:
            lines.append(f'已确认 {self.completed} 次')
        lines.append(f'结束时间 {self.finished_at}')
        if self.run_id:
            lines.append(f'运行编号 {self.run_id}')
        if self.status == 'failed':
            lines.append('可在本机日志中查看失败详情。')
        if self.missing_card_types:
            lines.append('已检查卡种 ' + ' → '.join(self.missing_card_types))
            lines.append('本次已跳过放置结界卡。')
        return f'YYS-MaaPlus · {name} · {status}', '\n'.join(lines)


def missing_barrier_card_types(details) -> tuple[str, ...]:
    types = details.get('missing_card_types') if isinstance(details, dict) else None
    if isinstance(types, (list, tuple)) and all(value in BARRIER_CARD_TYPES for value in types):
        return tuple(types)
    return ()


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Credentials are for the configured endpoint only.
        return None


def _post_json(url: str, payload: dict) -> dict:
    request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                      headers={'Content-Type': 'application/json', 'Accept': 'application/json'}, method='POST')
    try:
        with build_opener(_NoRedirect()).open(request, timeout=SEND_TIMEOUT) as response:
            raw = response.read(RESPONSE_LIMIT + 1)
    except HTTPError as error:
        error.close()
        raise PushError(f'推送接口返回 HTTP {error.code}') from None
    except (OSError, HTTPException) as error:
        reason = error.reason if isinstance(error, URLError) else error
        message = '推送请求超时，受理状态未知' if isinstance(reason, TimeoutError) else '无法连接推送服务或确认响应'
        raise PushError(message, outcome_unknown=True) from None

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
    parts = urlsplit(config.url)
    origin = _webhook_origin(parts)
    try:
        rendered = render_webhook(config, values)
        if config.method == 'GET':
            query = '&'.join(filter(None, (parts.query, rendered)))
            request = Request(parts._replace(query=query).geturl(), headers=config.headers, method='GET')
        else:
            request = Request(config.url, data=rendered.encode('utf-8'), headers=config.headers, method='POST')
            request.add_header('Content-Type', config.content_type)
        # The system proxy applies as it does for the other providers: Telegram and similar
        # services are only reachable through it on some networks.
        with build_opener(_NoRedirect()).open(request, timeout=SEND_TIMEOUT) as response:
            status = response.getcode()
    except HTTPError as error:
        status = error.code
        error.close()
    except (OSError, HTTPException, ValueError) as error:
        reason = error.reason if isinstance(error, URLError) else error
        message = '推送请求超时，受理状态未知' if isinstance(reason, TimeoutError) else '无法连接推送服务或确认响应'
        raise PushError(f'{message}（{origin}）', outcome_unknown=True) from None
    if not 200 <= status < 300:
        raise PushError(f'推送接口返回 HTTP {status}（{origin}）')


def send_push(config: PushConfig, title: str, content: str, *, notice: TaskNotice | None = None) -> None:
    config.require_credentials()
    if config.provider == 'webhook':
        _send_webhook(config, {
            'title': title, 'content': content, 'status': notice.status if notice else 'test',
            'task': notice.task_name if notice else '', 'device': notice.device_name if notice else '',
            'time': notice.finished_at if notice else datetime.now().astimezone().isoformat(timespec='seconds'),
        })
        return
    url, accepted_code = _FIXED_ENDPOINTS[config.provider]
    if config.provider == 'wxpusher':
        payload = {'appToken': config.token, 'uids': [config.uid],
                   'summary': title[:100], 'content': content, 'contentType': 1}
    else:
        payload = {'token': config.token, 'title': title, 'content': content, 'template': 'txt', 'channel': 'wechat'}
    result = _post_json(url, payload)
    _require_accepted(result.get('code'), accepted_code)
    if config.provider == 'wxpusher':
        recipients = result.get('data')
        if not isinstance(recipients, list) or len(recipients) != 1 or not isinstance(recipients[0], dict):
            raise PushError('WxPusher 未返回接收人的受理状态')
        _require_accepted(recipients[0].get('code'), accepted_code)


class PushNotifications:
    """Store local settings and deliver each selected outcome off the task thread."""

    def __init__(self, workspace: Path, *, on_quiet_drop: Callable[[TaskNotice, str], None] | None = None) -> None:
        self.path = Path(workspace) / '.maaplus/notifications.json'
        self._on_quiet_drop = on_quiet_drop
        self._settings_lock = RLock()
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
                config = PushConfig(**json.loads(self.path.read_text(encoding='utf-8')))
            except FileNotFoundError:
                self._cached_config = None
                return PushConfig()
            except (OSError, TypeError, ValueError, RecursionError):
                self._cached_config = None
                raise PushError('无法读取消息推送配置，请检查 .maaplus/notifications.json') from None
            self._cached_config = version, config
            return config

    def view(self) -> dict:
        return self._load().public_view()

    @contextmanager
    def locked_settings(self):
        with self._settings_lock:
            yield

    def config_snapshot(self) -> PushConfig:
        return self._load()

    def save(self, changes: dict) -> dict:
        with self._settings_lock:
            try:
                current = self._load()
            except PushError:
                current = PushConfig()
            values = asdict(current)
            if changes.keys() - values.keys():
                raise ValueError('消息推送设置中包含未知字段')
            if 'provider' in changes and changes['provider'] != values['provider']:
                values.update(token='', uid='', enabled=False)
                for key in _WEBHOOK_FIELDS:
                    del values[key]
            config = PushConfig(**{**values, **changes})
            if config.provider == 'webhook' and ('url' in changes or 'provider' in changes):
                config.require_credentials()
            self._write(config)
            self._cached_config = None
        return config.public_view()

    def _write(self, config: PushConfig) -> None:
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent,
                                    prefix='.notifications-', suffix='.tmp', delete=False) as file:
                temporary = Path(file.name)
                json.dump(config.storage_values(), file, ensure_ascii=False, indent=2)
                file.write('\n')
                file.flush()
            for attempt in range(8):
                try:
                    temporary.replace(self.path)
                    temporary = None
                    break
                except PermissionError:
                    if attempt == 7:
                        raise
                    time.sleep(0.01 * (attempt + 1))
        except OSError:
            raise PushError('无法保存消息推送设置') from None
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def test(self) -> dict:
        config = self._load()
        send_push(config, 'YYS-MaaPlus · 推送测试', '这是一条测试消息，用于确认任务结果通知的接收渠道。')
        return {'accepted': True, 'provider': config.provider}

    def destination_for(self, notice: TaskNotice) -> str:
        config = self._load()
        if not config.includes(notice) or self._quiet_drop(config, notice):
            return ''
        return config.delivery_key()

    def _quiet_drop(self, config: PushConfig, notice: TaskNotice) -> bool:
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

    def publish(
        self, notice: TaskNotice, on_error: Callable[[str], None], *,
        destination: str | None = None,
        before_send: Callable[[], bool] | None = None,
        on_settled: Callable[[str], None] | None = None,
    ) -> bool:
        """Return False if the bounded queue could not accept the notice yet."""
        stock_shortage = notice.status == 'skipped' and notice.missing_card_types
        if notice.status not in ('done', 'failed') and not stock_shortage:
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
        try:
            job = self._executor.submit(self._deliver, config, notice, on_error, before_send)
        except RuntimeError:  # The console is shutting down.
            self._slots.release()
            return False

        def settled(future):
            self._slots.release()
            if not on_settled:
                return
            if future.cancelled():
                on_settled('pending')
                return
            try:
                status = future.result()
            except Exception:
                _LOGGER.exception('消息推送回调执行异常')
                on_error(f'{PROVIDERS[config.provider]} · 推送发送异常')
                status = 'failed'
            on_settled(status)

        job.add_done_callback(settled)
        return True

    def _deliver(self, config, notice, on_error, before_send) -> str:
        try:
            current = self._load()
            if current != config or self._quiet_drop(current, notice):
                return 'skipped'
            if before_send and not before_send():
                return 'pending'
            send_push(config, *notice.message(), notice=notice)
        except PushError as error:
            on_error(f'{PROVIDERS[config.provider]} · {error}')
            return 'unknown' if error.outcome_unknown else 'failed'
        return 'sent'

    def close(self, *, flush: bool = False) -> None:
        self._executor.shutdown(wait=flush, cancel_futures=not flush)
