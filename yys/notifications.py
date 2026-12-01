"""Task-result push notifications shared by the CLI and the console."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import BoundedSemaphore, RLock
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .settings import BARRIER_CARD_TYPES


PROVIDERS = {
    'wxpusher': ('WxPusher', 'https://wxpusher.zjiecode.com/api/send/message', 1000),
    'pushplus': ('pushplus', 'https://www.pushplus.plus/send', 200),
}
SEND_TIMEOUT = 8
RESPONSE_LIMIT = 64 * 1024
PENDING_LIMIT = 32
_TASK_KEY = re.compile(r'[a-z][a-z0-9_]*')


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
class PushConfig:
    enabled: bool = False
    provider: str = 'wxpusher'
    on_success: bool = True
    on_failure: bool = True
    uid: str = ''
    token: str = field(default='', repr=False)
    task_keys: tuple[str, ...] | None = None
    on_preview: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.provider, str) or self.provider not in PROVIDERS:
            raise ValueError('请选择 WxPusher 或 pushplus')
        if any(type(value) is not bool for value in (self.enabled, self.on_success, self.on_failure, self.on_preview)):
            raise ValueError('推送开关必须是布尔值')
        if self.task_keys is not None:
            if not isinstance(self.task_keys, (list, tuple)) or any(
                not isinstance(key, str) or not _TASK_KEY.fullmatch(key) for key in self.task_keys
            ):
                raise ValueError('推送任务必须是任务标识列表')
            object.__setattr__(self, 'task_keys', tuple(sorted(set(self.task_keys))))
        object.__setattr__(self, 'token', _credential(self.token, 'Token'))
        object.__setattr__(self, 'uid', _credential(self.uid, '接收人 UID') if self.provider == 'wxpusher' else '')
        if self.enabled:
            self.require_credentials()
            if not (self.on_success or self.on_failure):
                raise ValueError('至少选择一种任务结果')

    def require_credentials(self) -> None:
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
        values = asdict(self)
        values['has_token'] = bool(values.pop('token'))
        if self.task_keys is not None:
            values['task_keys'] = list(self.task_keys)
        return values

    def storage_values(self) -> dict:
        values = asdict(self)
        # Preserve delivery keys already recorded in the completion journal.
        if self.task_keys is None:
            del values['task_keys']
        if self.on_preview:
            del values['on_preview']
        return values

    def delivery_key(self) -> str:
        return hashlib.sha256(json.dumps(self.storage_values(), sort_keys=True).encode()).hexdigest()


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
        # Credentials are for the configured provider's exact HTTPS endpoint.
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


def send_push(config: PushConfig, title: str, content: str) -> None:
    config.require_credentials()
    _label, url, accepted_code = PROVIDERS[config.provider]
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

    def __init__(self, workspace: Path) -> None:
        self.path = Path(workspace) / '.maaplus/notifications.json'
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

    def save(self, changes: dict) -> dict:
        with self._settings_lock:
            values = asdict(self._load())
            if changes.keys() - values.keys():
                raise ValueError('消息推送设置中包含未知字段')
            if 'provider' in changes and changes['provider'] != values['provider']:
                values.update(token='', uid='', enabled=False)
            config = PushConfig(**{**values, **changes})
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
            temporary.replace(self.path)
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
        return config.delivery_key() if config.includes(notice) else ''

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
        if not config.includes(notice) or (destination is not None and destination != config.delivery_key()):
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
            if on_settled:
                on_settled('pending' if future.cancelled() else future.result())

        job.add_done_callback(settled)
        return True

    def _deliver(self, config, notice, on_error, before_send) -> str:
        try:
            if self._load() != config:
                return 'skipped'
            if before_send and not before_send():
                return 'pending'
            send_push(config, *notice.message())
        except PushError as error:
            on_error(f'{PROVIDERS[config.provider][0]} · {error}')
            return 'unknown' if error.outcome_unknown else 'failed'
        return 'sent'

    def close(self, *, flush: bool = False) -> None:
        self._executor.shutdown(wait=flush, cancel_futures=not flush)
