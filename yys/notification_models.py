"""Notification settings, webhook templates, and task-result message types."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
import hashlib
import json
import re
from urllib.parse import SplitResult, parse_qsl, quote, urlencode, urlsplit, urlunsplit

from .settings import BARRIER_CARD_TYPES
from . import webhook_transport


PROVIDERS = {'wxpusher': 'WxPusher', 'pushplus': 'pushplus', 'webhook': 'Webhook',
             'feishu': '飞书', 'dingtalk': '钉钉', 'telegram': 'Telegram', 'bark': 'Bark'}
SEVERITIES = ('INFO', 'ACTION_REQUIRED', 'CRITICAL')
DEFAULT_WEBHOOK_TEMPLATE = '{"title": "{title}", "content": "{content}"}'
_WEBHOOK_FIELDS = ('url', 'method', 'content_type', 'headers', 'body_template')
_JSON_TYPE = 'application/json'
_FORM_TYPE = 'application/x-www-form-urlencoded'
_PLACEHOLDERS = ('title', 'content', 'status', 'task', 'device', 'time', 'error_category', 'stuck_class',
                 'scene', 'phase', 'image_base64', 'severity')
_PLACEHOLDER = re.compile(r'\{([\w.-]+)\}')
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_FORBIDDEN_HEADERS = frozenset({
    'host', 'cookie', 'transfer-encoding', 'content-length', 'connection', 'proxy-authorization',
    'proxy-connection', 'upgrade', 'trailer', 'te', 'expect', 'origin',
})
_CLOCK_TIME = re.compile(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]')
_TASK_KEY = re.compile(r'[a-z][a-z0-9_]*')


class PushError(RuntimeError):
    """A diagnostic safe to show in the console or on stderr."""

    def __init__(self, message: str, *, outcome_unknown: bool = False, retryable: bool = False) -> None:
        super().__init__(message)
        self.outcome_unknown = outcome_unknown
        self.retryable = retryable


class LockedPushVault(PushError):
    """Notification delivery is unavailable until the administrator resets the vault."""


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
        if self.start == self.end:
            raise ValueError('免打扰起止时间不能相同')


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
        if name in _FORBIDDEN_HEADERS:
            raise ValueError('Webhook 不支持改写请求路由、会话及传输控制头')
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
    signing_secret: str = field(default='', repr=False)
    channels: dict[str, dict] = field(default_factory=dict, repr=False)
    severities: tuple[str, ...] = SEVERITIES
    lan_deep_links: bool = False
    allow_private_webhook: bool = False
    daily_digest_at: str = ''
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
            raise ValueError('未知消息推送渠道')
        if any(type(value) is not bool for value in (self.enabled, self.on_success, self.on_failure, self.on_preview,
                                                     self.lan_deep_links, self.allow_private_webhook)):
            raise ValueError('推送开关必须是布尔值')
        if self.daily_digest_at != '' and (not isinstance(self.daily_digest_at, str) or not _CLOCK_TIME.fullmatch(self.daily_digest_at)):
            raise ValueError('日报推送时间必须使用 HH:MM 格式')
        if not isinstance(self.channels, dict) or len(self.channels) > 16:
            raise ValueError('最多配置 16 个命名推送渠道')
        for name, options in self.channels.items():
            if (not isinstance(name, str) or not 1 <= len(name.strip()) <= 40 or not isinstance(options, dict)
                    or 'channels' in options):
                raise ValueError('命名推送渠道格式无效')
            PushConfig(**options)
        if not isinstance(self.severities, (list, tuple)) or any(level not in SEVERITIES for level in self.severities):
            raise ValueError('推送告警等级无效')
        object.__setattr__(self, 'severities', tuple(self.severities))
        object.__setattr__(self, 'signing_secret', _credential(self.signing_secret, '签名密钥'))
        if self.task_keys is not None:
            if not isinstance(self.task_keys, (list, tuple)) or any(
                not isinstance(key, str) or not _TASK_KEY.fullmatch(key) for key in self.task_keys
            ):
                raise ValueError('推送任务必须是任务标识列表')
            object.__setattr__(self, 'task_keys', tuple(sorted(set(self.task_keys))))
        object.__setattr__(self, 'token', _credential(self.token, 'Token') if self.provider != 'webhook' else '')
        object.__setattr__(self, 'uid', _credential(self.uid, '接收人 UID') if self.provider in ('wxpusher', 'telegram') else '')
        if isinstance(self.quiet_hours, dict):
            if self.quiet_hours.keys() - {'enabled', 'start', 'end'}:
                raise ValueError('免打扰设置中包含未知字段')
            object.__setattr__(self, 'quiet_hours', QuietHours(**self.quiet_hours))
        elif self.quiet_hours is not None and not isinstance(self.quiet_hours, QuietHours):
            raise ValueError('免打扰设置格式有误')
        if self.provider == 'webhook':
            if self.url is not None:
                object.__setattr__(self, 'url', _webhook_url(self.url))
                webhook_transport.validate_host(urlsplit(self.url).hostname, self.allow_private_webhook)
            if self.method not in ('POST', 'GET'):
                raise ValueError('Webhook 请求方法必须是 POST 或 GET')
            if self.content_type not in (_JSON_TYPE, _FORM_TYPE, 'text/plain', 'multipart/form-data'):
                raise ValueError('Webhook 内容类型无效')
            object.__setattr__(self, 'headers', _validate_headers(self.headers))
            _check_template(self)
        if self.enabled:
            self.require_credentials()
            if not (self.on_success or self.on_failure or self.daily_digest_at or self.channels):
                raise ValueError('至少选择一种任务结果')

    def require_credentials(self) -> None:
        if self.channels:
            if not any(PushConfig(**values).enabled for values in self.channels.values()):
                raise ValueError('请开启至少一个命名推送渠道')
            return
        if self.provider == 'telegram' and not self.uid:
            raise ValueError('请填写 Telegram chat_id')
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
        if not self.enabled:
            return False
        if self.channels and not any(PushConfig(**opts).includes(notice) for opts in self.channels.values()):
            return False
        if notice.task_key == 'daily_digest':
            return True
        if notice.severity not in self.severities or (self.task_keys is not None and notice.task_key not in self.task_keys):
            return False
        if notice.status == 'done':
            return self.on_success and (self.on_preview or not notice.previewed)
        if notice.status == 'failed':
            return self.on_failure
        if notice.status in ('maintenance_wait', 'runtime_limit'):
            return True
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
        if self.signing_secret:
            values.pop('signing_secret', None)
            values['has_signing_secret'] = True
        if self.channels:
            values['channels'] = {name: PushConfig(**opts).public_view() for name, opts in self.channels.items()}
        return values

    def storage_values(self) -> dict:
        values = asdict(self)
        # Preserve delivery keys already recorded in the completion journal.
        if not self.daily_digest_at:
            del values['daily_digest_at']
        if not self.lan_deep_links:
            del values['lan_deep_links']
        if not self.allow_private_webhook:
            del values['allow_private_webhook']
        if not self.channels:
            del values['channels']
        if not self.signing_secret:
            del values['signing_secret']
        if self.severities == SEVERITIES:
            del values['severities']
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
        for options in values.get('channels', {}).values():
            options.pop('quiet_hours', None)
        return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def _updated_config(current, changes):
    values = asdict(current)
    if changes.keys() - values.keys():
        raise ValueError('消息推送设置中包含未知字段')
    if 'provider' in changes and changes['provider'] != values['provider']:
        values.update(token='', uid='', signing_secret='', enabled=False)
        for key in _WEBHOOK_FIELDS:
            del values[key]
    if 'quiet_hours' in changes and isinstance(changes['quiet_hours'], dict):
        changes = {**changes, 'quiet_hours': {**asdict(current.quiet_hours or QuietHours()), **changes['quiet_hours']}}
    if 'channels' in changes:
        patches = changes['channels']
        if not isinstance(patches, dict):
            raise ValueError('命名推送渠道格式无效')
        channels = values['channels']
        for name, patch in patches.items():
            if patch is None:
                channels.pop(name, None)
                continue
            if not isinstance(patch, dict) or 'channels' in patch:
                raise ValueError('命名推送渠道格式无效')
            channels[name] = _updated_config(PushConfig(**channels.get(name, {})), patch).storage_values()
        changes = {**changes, 'channels': channels}
    config = PushConfig(**{**values, **changes})
    if config.provider == 'webhook' and ('url' in changes or 'provider' in changes):
        config.require_credentials()
    return config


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
    error_category: str = ''
    stuck_class: str = ''
    scene: str = ''
    phase: str = ''
    deep_link: str = ''
    occurrences: int = 1
    login_verification_image: bool | None = None

    @property
    def severity(self):
        if self.status == 'failed':
            return 'CRITICAL' if self.error_category in ('账号被顶', '画面卡死', '网络断开') else 'ACTION_REQUIRED'
        return 'ACTION_REQUIRED' if self.missing_card_types else 'INFO'

    def message(self) -> tuple[str, str]:
        name = ' '.join(self.task_name.split())[:64]
        status = {'done': '已完成', 'failed': '失败', 'skipped': '所选卡种无库存', 'maintenance_wait': '维护等待',
                  'runtime_limit': '已达每日运行上限'}[self.status]
        if self.previewed and self.status == 'done':
            name += '（仅预览）'
        lines = [f'{name} · {status}']
        if self.device_name:
            lines.append('设备 ' + ' '.join(self.device_name.split())[:80])
        if self.error_category:
            lines.append(self.error_category)
        if self.occurrences > 1:
            lines.append(f'过去 15 分钟共报告 {self.occurrences} 次相同故障')
        if self.reason and (self.status != 'failed' or self.error_category == '账号登录待验证'):
            lines.append(self.reason)
        if self.deep_link:
            lines.append(self.deep_link)
        if self.completed is not None and self.target and self.target > 0:
            lines.append(f'已确认进度 {self.completed}/{self.target}')
        elif self.completed:
            lines.append(f'已确认 {self.completed} 次')
        lines.append(f'{"检测时间" if self.status == "maintenance_wait" else "结束时间"} {self.finished_at}')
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
