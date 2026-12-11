"""Encrypted conditional backup synchronization for an operator's own storage."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
import json
import logging
from pathlib import Path
import re
from threading import RLock
from time import monotonic
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request
from uuid import uuid4

from . import backup_crypto, vault, webhook_transport
from .atomic_io import atomic_write_text
from .console.backup import MAX_UPLOAD_BYTES
from .notifications import _webhook_url


logger = logging.getLogger(__name__)
_SECRET_FIELDS = ('archive_password', 'username', 'password', 'access_key', 'secret_key', 'session_token')
_ETAG = re.compile(r'"[!-~]{1,200}"\Z')
_DIGEST = re.compile(r'sha256:[0-9a-f]{64}\Z')


class CloudConflict(ValueError):
    """The remote copy changed since the last successful write or restore."""


def _etag(value, *, weak=False):
    tag = value.removeprefix('W/') if weak and isinstance(value, str) else value
    if not isinstance(tag, str) or not _ETAG.fullmatch(tag) or '"' in tag[1:-1]:
        raise ValueError('远端提供的 ETag 无效')
    return value


def _content_revision(data):
    return 'sha256:' + sha256(data).hexdigest()


@dataclass(frozen=True)
class CloudSettings:
    enabled: bool = False
    provider: str = 'webdav'
    url: str = ''
    allow_private: bool = False
    username: str = field(default='', repr=False)
    password: str = field(default='', repr=False)
    access_key: str = field(default='', repr=False)
    secret_key: str = field(default='', repr=False)
    session_token: str = field(default='', repr=False)
    archive_password: str = field(default='', repr=False)
    bucket: str = ''
    key: str = 'yys-maaplus.yysbak'
    region: str = 'us-east-1'
    interval_minutes: int = 360

    def __post_init__(self):
        if (self.provider not in ('webdav', 's3') or type(self.enabled) is not bool
                or type(self.allow_private) is not bool or type(self.interval_minutes) is not int
                or not 15 <= self.interval_minutes <= 10080):
            raise ValueError('云同步渠道、开关或间隔无效')
        if any(not isinstance(value, str) or len(value) > 2048 or any(ord(c) < 32 for c in value)
               for value in (self.url, self.bucket, self.key, self.region, *(getattr(self, k) for k in _SECRET_FIELDS))):
            raise ValueError('云同步参数无效')
        if self.url:
            normalized = _webhook_url(self.url)
            parts = urlsplit(normalized)
            if parts.scheme != 'https' or parts.query:
                raise ValueError('云同步地址须为无查询参数的 HTTPS 地址')
            webhook_transport.validate_host(parts.hostname, self.allow_private)
            if self.provider == 's3' and any(piece in ('.', '..') for piece in unquote(parts.path).split('/')):
                raise ValueError('S3 地址包含无效的路径段')
            object.__setattr__(self, 'url', normalized)
        if self.enabled:
            self.require_settings()

    def require_settings(self):
        if not 8 <= len(self.archive_password) <= 200:
            raise ValueError('请提供 8 至 200 个字符的备份口令')
        if self.provider == 'webdav':
            if not self.url or not urlsplit(self.url).path.endswith('.yysbak'):
                raise ValueError('请指定 WebDAV 压缩备份文件的 HTTPS 地址')
        elif (not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]', self.bucket)
              or not self.key.endswith('.yysbak') or not re.fullmatch(r'[a-z0-9-]{2,36}', self.region)
              or (self.url and any(piece in ('', '.', '..') for piece in self.key.split('/')))
              or not self.access_key or not self.secret_key):
            raise ValueError('请填写 S3 存储桶、备份对象及访问密钥')

    @property
    def destination(self):
        return sha256(json.dumps([self.provider, self.url, self.bucket, self.key, self.region]).encode()).hexdigest()

    def public_view(self):
        values = asdict(self)
        for name in _SECRET_FIELDS:
            values['has_' + name] = bool(values.pop(name))
        return values


class WebDAVStore:
    def __init__(self, config):
        self.config = config

    def _request(self, method, *, data=None, headers=None, max_bytes=0):
        config = self.config
        headers = {'Cache-Control': 'no-cache', **(headers or {})}
        if config.username or config.password:
            auth = b64encode(f'{config.username}:{config.password}'.encode()).decode()
            headers['Authorization'] = 'Basic ' + auth
        request = Request(config.url, data=data, headers=headers, method=method)
        try:
            status, response, content = webhook_transport.exchange(
                request, timeout=10, allow_private=config.allow_private, max_bytes=max_bytes,
            )
        except (OSError, HTTPException, ValueError):
            raise ValueError('WebDAV 连接失败或响应超出限制') from None
        if status == 404 and method in ('HEAD', 'GET'):
            return None, b''
        if status in (409, 412, 423):
            raise CloudConflict('云端备份已变化，请重新预览')
        if not 200 <= status < 300:
            raise ValueError(f'WebDAV 返回 HTTP {status}')
        return response, content

    @staticmethod
    def _tag(headers):
        return _etag(headers['etag'], weak=True) if headers.get('etag') else ''

    @contextmanager
    def _lock_resource(self):
        body = (b'<?xml version="1.0"?><D:lockinfo xmlns:D="DAV:"><D:lockscope><D:exclusive/>'
                b'</D:lockscope><D:locktype><D:write/></D:locktype></D:lockinfo>')
        result, _ = self._request('LOCK', data=body, headers={
            'Depth': '0', 'Timeout': 'Second-90', 'Content-Type': 'application/xml',
        })
        token = result.get('lock-token', '')
        if not re.fullmatch(r'<[A-Za-z][A-Za-z0-9+.-]*:[^\s<>]{1,500}>', token):
            raise ValueError('WebDAV 未返回有效的文件锁')
        try:
            yield token
        finally:
            try:
                self._request('UNLOCK', headers={'Lock-Token': token})
            except (OSError, ValueError):
                logger.warning('WebDAV 文件锁未能提前释放，将等待过期')

    def head(self):
        response, _ = self._request('HEAD')
        if response is None:
            return ''
        tag = self._tag(response)
        return tag if tag and not tag.startswith('W/') else self.get()[0]

    def get(self):
        response, content = self._request('GET', max_bytes=MAX_UPLOAD_BYTES)
        if response is None:
            return '', b''
        tag = self._tag(response)
        return (tag if tag and not tag.startswith('W/') else _content_revision(content)), content

    def _put(self, data, precondition):
        response, _ = self._request('PUT', data=data, headers={
            **precondition, 'Content-Type': 'application/octet-stream',
        })
        tag = self._tag(response)
        if tag and not tag.startswith('W/'):
            return tag
        current, stored = self.get()
        if stored != data:
            raise CloudConflict('云端备份已变化，请重新预览')
        return current

    def put(self, data, expected):
        if not expected:
            return self._put(data, {'If-None-Match': '*'})
        if not _DIGEST.fullmatch(expected):
            return self._put(data, {'If-Match': _etag(expected)})
        response, content = self._request('GET', max_bytes=MAX_UPLOAD_BYTES)
        if response is None or _content_revision(content) != expected:
            raise CloudConflict('云端备份已变化，请重新预览')
        tag = self._tag(response)
        if tag:
            # WebDAV If supports entity tags that HTTP If-Match would reject as weak.
            condition = {'If': f'([{tag}])'} if tag.startswith('W/') else {'If-Match': tag}
            return self._put(data, condition)
        with self._lock_resource() as token:
            response, content = self._request('GET', max_bytes=MAX_UPLOAD_BYTES)
            if response is None or _content_revision(content) != expected:
                raise CloudConflict('云端备份已变化，请重新预览')
            return self._put(data, {'If': f'({token})'})


class S3Store:
    def __init__(self, config, client=None):
        self.config = config
        self.reference = {'Bucket': config.bucket, 'Key': config.key}
        if client is None and not config.url:
            try:
                import boto3
                from botocore.config import Config
            except ImportError:
                raise ValueError('S3 同步需要安装 cloud 可选依赖') from None
            options = Config(connect_timeout=5, read_timeout=10, retries={'total_max_attempts': 1},
                             proxies={}, s3={'addressing_style': 'path'}, signature_version='s3v4',
                             ignore_configured_endpoint_urls=True)
            client = boto3.client('s3', config=options, region_name=config.region,
                                  aws_access_key_id=config.access_key, aws_secret_access_key=config.secret_key,
                                  aws_session_token=config.session_token or None)
        self.client = client

    def _signed_request(self, method, *, data=None, headers=None):
        try:
            from botocore.auth import S3SigV4Auth
            from botocore.awsrequest import AWSRequest
            from botocore.credentials import Credentials
        except ImportError:
            raise ValueError('S3 同步需要安装 cloud 可选依赖') from None

        config = self.config
        if not config.url:
            raise ValueError('缺少 S3 兼容端点')
        region = 'auto' if urlsplit(config.url).hostname.endswith('.r2.cloudflarestorage.com') else config.region
        url = config.url.rstrip('/') + '/' + quote(config.bucket, safe='') + '/' + quote(config.key, safe='/')
        request = AWSRequest(method=method, url=url, data=data, headers=headers or {})
        credentials = Credentials(config.access_key, config.secret_key, config.session_token or None)
        S3SigV4Auth(credentials, 's3', region).add_auth(request)
        try:
            status, response, body = webhook_transport.exchange(
                Request(url, data=data, headers=dict(request.headers.items()), method=method),
                timeout=10, allow_private=config.allow_private, max_bytes=MAX_UPLOAD_BYTES if method == 'GET' else 0,
            )
        except (ValueError, OSError, HTTPException) as error:
            raise ValueError('S3 连接失败或响应超出限制') from error
        if status == 404 and method in ('HEAD', 'GET'):
            return '', b''
        if status in (409, 412):
            raise CloudConflict('云端备份已变化，请重新预览')
        if not 200 <= status < 300:
            raise ValueError(f'S3 返回 HTTP {status}')
        return _etag(response.get('etag')), body

    def _call(self, name, **kwargs):
        try:
            return getattr(self.client, name)(**self.reference, **kwargs)
        except Exception as error:
            response = getattr(error, 'response', {})
            status = response.get('ResponseMetadata', {}).get('HTTPStatusCode')
            if status == 404 and name in ('head_object', 'get_object'):
                return None
            if status in (409, 412):
                raise CloudConflict('云端备份已变化，请重新预览') from None
            raise ValueError('S3 请求失败，请检查访问权限与存储桶') from None

    def head(self):
        if self.client is None:
            return self._signed_request('HEAD')[0]
        result = self._call('head_object')
        return _etag(result.get('ETag')) if result else ''

    def get(self):
        if self.client is None:
            return self._signed_request('GET')
        result = self._call('get_object')
        if result is None:
            return '', b''
        with closing(result['Body']) as body:
            data = body.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError('云端备份文件超出大小限制')
        return _etag(result.get('ETag')), data

    def put(self, data, expected):
        if self.client is None:
            return self._signed_request('PUT', data=data, headers={
                'Content-Type': 'application/octet-stream',
                'If-Match' if expected else 'If-None-Match': _etag(expected) if expected else '*',
            })[0]
        condition = {'IfMatch': expected} if expected else {'IfNoneMatch': '*'}
        result = self._call('put_object', Body=data, ContentType='application/octet-stream', **condition)
        return _etag(result.get('ETag'))


class CloudSync:
    def __init__(self, workspace, export_backup, import_backup, *, store_factory=None):
        root = Path(workspace) / '.maaplus'
        self.settings_path = root / 'cloud-sync.json'
        self.state_path = root / 'cloud-sync-state.json'
        self.export_backup = export_backup
        self.import_backup = import_backup
        self.store_factory = store_factory or (lambda config: WebDAVStore(config) if config.provider == 'webdav'
                                                else S3Store(config))
        self.lock = RLock()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='yys-cloud-sync')
        self.job = None
        self.next_attempt = 0
        self.syncing = False

    @staticmethod
    def _document(path):
        try:
            if path.stat().st_size > 4 * 1024**2:
                raise ValueError('云同步状态文件过大')
            document = json.loads(path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}
        if not isinstance(document, dict):
            raise ValueError('云同步状态格式无效')
        return document

    @staticmethod
    def _quarantine(path):
        destination = path.with_name(f'{path.name}.corrupt-{uuid4().hex[:12]}')
        try:
            path.replace(destination)
        except FileNotFoundError:
            return
        logger.warning('已隔离损坏的云同步文件：%s', path.name)

    def _settings(self):
        try:
            values, _ = vault.unwrap(self._document(self.settings_path))
            return CloudSettings(**values)
        except (ValueError, TypeError, RecursionError):
            self._quarantine(self.settings_path)
            return CloudSettings()

    def _state(self):
        try:
            state = self._document(self.state_path)
            if any(not isinstance(state.get(key, ''), str) for key in ('destination', 'revision', 'last_sync_at', 'last_error')):
                raise ValueError('云同步状态格式无效')
            return state
        except (ValueError, TypeError, RecursionError):
            self._quarantine(self.state_path)
            return {}

    def _record(self, config, version):
        with self.lock:
            atomic_write_text(self.state_path, json.dumps({
                'destination': config.destination, 'revision': version,
                'last_sync_at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'last_error': '',
            }))

    @contextmanager
    def _operation(self):
        with self.lock:
            if self.syncing:
                raise ValueError('云同步正在运行')
            self.syncing = True
        try:
            yield
        except (OSError, ValueError, RuntimeError) as error:
            message = ('云端备份有变化，请重新预览。' if isinstance(error, CloudConflict) else
                       vault.LOCKED_MESSAGE if isinstance(error, vault.VaultLocked) else '云同步失败，请检查连接与配置。')
            with self.lock:
                try:
                    atomic_write_text(self.state_path, json.dumps({**self._state(), 'last_error': message}))
                except OSError:
                    logger.warning('无法记录云同步失败状态')
            raise
        finally:
            with self.lock:
                self.syncing = False

    def view(self):
        with self.lock:
            state = self._state()
            try:
                config = self._settings()
            except vault.VaultLocked:
                return {**CloudSettings().public_view(), 'revision': '', 'syncing': self.syncing,
                        'last_sync_at': '', 'last_error': vault.LOCKED_MESSAGE, 'vault_locked': True}
            same = state.get('destination') == config.destination
            return {**config.public_view(), 'revision': state.get('revision', '') if same else '',
                    'last_sync_at': state.get('last_sync_at', '') if same else '',
                    'last_error': state.get('last_error', ''), 'syncing': self.syncing}

    def configure(self, options):
        if not isinstance(options, dict):
            raise ValueError('云同步参数无效')
        options = dict(options)
        reset = options.pop('reset_vault', False)
        if type(reset) is not bool or options.keys() - CloudSettings.__dataclass_fields__.keys():
            raise ValueError('云同步参数无效')
        for key in _SECRET_FIELDS:
            if options.get(key) == '':
                options.pop(key, None)
        with self.lock:
            if self.syncing:
                raise ValueError('云同步正在运行')
            try:
                previous = self._settings()
            except vault.VaultLocked:
                if not reset:
                    raise
                previous = CloudSettings()
            config = CloudSettings(**{**asdict(previous), **options})
            atomic_write_text(self.settings_path, json.dumps(vault.wrap(asdict(config)), ensure_ascii=False))
            self.next_attempt = 0
            return self.view()

    def push(self, *, automatic=False):
        with self._operation():
            with self.lock:
                config, state = self._settings(), self._state()
            if automatic and not config.enabled:
                return None
            config.require_settings()
            store = self.store_factory(config)
            expected = state.get('revision', '') if state.get('destination') == config.destination else ''
            if store.head() != expected:
                raise CloudConflict('云端备份已变化，请先预览并恢复')
            content, _ = self.export_backup(password=config.archive_password, include_state=True)
            version = store.put(content, expected)
            self._record(config, version)
            return {'revision': version}

    def restore(self, *, dry_run=True, revision='', **options):
        if type(dry_run) is not bool or not isinstance(revision, str):
            raise ValueError('云端恢复选项无效')
        with self._operation():
            with self.lock:
                config = self._settings()
            config.require_settings()
            current, content = self.store_factory(config).get()
            if not current or not content.startswith(backup_crypto.MAGIC):
                raise ValueError('云端没有可用的加密备份文件')
            if not dry_run and current != revision:
                raise CloudConflict('云端备份已变化，请重新预览')
            result = self.import_backup(content, dry_run=dry_run, password=config.archive_password, **options)
            if not dry_run:
                self._record(config, current)
            return {**result, 'revision': current}

    def poll(self):
        with self.lock:
            if not self.settings_path.is_file() or monotonic() < self.next_attempt:
                return
            if self.job is None or self.job.done():
                self.next_attempt = monotonic() + 900
                self.job = self.executor.submit(self._sync_if_enabled)

    def _sync_if_enabled(self):
        try:
            with self.lock:
                config = self._settings()
                self.next_attempt = monotonic() + config.interval_minutes * 60
            if config.enabled:
                self.push(automatic=True)
        except (ValueError, OSError, RuntimeError) as error:
            logger.warning('后台云同步未完成（%s）', type(error).__name__)

    def close(self):
        self.executor.shutdown(wait=True, cancel_futures=True)
