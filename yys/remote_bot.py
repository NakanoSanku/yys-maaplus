"""Strict chat commands and encrypted, opt-in outbound bot configuration."""

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import logging
from pathlib import Path
from queue import Empty, Full, Queue
import re
from shlex import split
from threading import Event, RLock, Thread
from time import monotonic

from PIL import Image

from . import vault
from .console.models import read_json, write_json
from .console.safety import OperatorOptionsDenied
from .paths import within_project


logger = logging.getLogger(__name__)
PROVIDERS = ('telegram', 'feishu', 'dingtalk')
COMMON_FIELDS = {'enabled', 'allowed_chat_ids', 'allowed_user_ids'}
CONFIG_FIELDS = {
    'telegram': {'token'},
    'feishu': {'app_id', 'secret_key', 'signing_secret', 'verification_token'},
    'dingtalk': {'app_id', 'secret_key', 'card_template_id'},
}
SECRET_FIELDS = {'token', 'secret_key', 'signing_secret', 'verification_token'}
COMMANDS = frozenset({'status', 'shot', 'queue', 'digest', 'pending', 'pause', 'resume', 'skip', 'stop', 'run', 'dismiss-hold'})
_CONTROL_COMMANDS = frozenset({'pause', 'resume', 'skip', 'stop', 'run', 'dismiss-hold'})
_REMOTE_ID = re.compile(r'[A-Za-z0-9_.:@$=+/\-]{1,160}\Z')
_RETRY_SECONDS = 2
_MAX_RETRY_SECONDS = 60
_STABLE_CONNECTION_SECONDS = 60


@dataclass(frozen=True)
class Inbound:
    provider: str
    user: str
    chat: str
    event: str
    text: str
    private: bool = False


@dataclass(frozen=True)
class Reply:
    status: int
    text: str = ''
    image: bytes | None = None
    controls: bool = False
    age_seconds: float | None = None


def parse_command(text):
    if (not isinstance(text, str) or not 1 <= len(text) <= 280 or any(ord(char) < 32 for char in text)
            or re.search(r'(?:^|\s)--|[{};\\]', text)):
        raise OperatorOptionsDenied('命令包含未获准的参数')
    parts = split(text)
    if not parts or not parts[0].startswith('/'):
        raise OperatorOptionsDenied('不支持此聊天命令')
    command, _, _ = parts[0][1:].partition('@')
    if command not in COMMANDS:
        raise OperatorOptionsDenied('不支持此聊天命令')
    values = parts[1:]
    minimum, maximum = (
        (0, 2) if command == 'shot' else
        (1, 1) if command == 'dismiss-hold' else
        (1, 3) if command == 'run' else
        (0, 1) if command in ('queue', 'pause', 'resume', 'skip', 'stop') else (0, 0)
    )
    if not minimum <= len(values) <= maximum:
        raise ValueError('命令参数数量不正确')
    return command, values


def _approved(inbound, settings):
    if (not inbound.user or not inbound.chat or not settings.get('enabled')
            or not _REMOTE_ID.fullmatch(inbound.user) or not _REMOTE_ID.fullmatch(inbound.chat)):
        return False
    chats = settings.get('allowed_chat_ids', ())
    users = settings.get('allowed_user_ids', ())
    if chats and inbound.chat not in chats:
        return False
    if users:
        return inbound.user in users
    return inbound.provider == 'telegram' and inbound.private and inbound.user == inbound.chat and inbound.chat in chats


def _shot(service, identity, *, fresh=True):
    png, _, age = service.remote_frames.get(identity, fresh=fresh)
    if not png or len(png) > 6 * 1024**2:
        raise ValueError('当前没有可分享的设备截图')
    output = BytesIO()
    try:
        with Image.open(BytesIO(png)) as title:
            if title.format != 'PNG' or title.width > 1920 or title.height > 1080:
                raise ValueError('设备截图尺寸无效')
            title.thumbnail((900, 540))
            title.convert('RGB').save(output, 'JPEG', quality=77)
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError('设备截图不可读取') from error
    return output.getvalue(), age


class BotCommands:
    def __init__(self, service):
        self.service = service
        self.receipts = service.workspace_dir / '.maaplus/console/bot-receipts.json'
        self._lock = RLock()
        self._received = None
        self._unsaved = 0

    def _claim(self, request, *, persist):
        if not request.event or len(request.event) > 200:
            raise ValueError('缺少聊天平台的事件标识')
        key = sha256((request.provider + '\0' + request.event).encode()).hexdigest()
        with self._lock:
            if self._received is None:
                path = within_project(self.receipts, self.service.workspace_dir)
                if path.is_file() and path.stat().st_size > 128 * 1024:
                    raise ValueError('聊天回执格式无效')
                items = read_json(path, [])
                if (not isinstance(items, list) or len(items) > 1024
                        or any(not isinstance(item, str) or not re.fullmatch('[0-9a-f]{64}', item) for item in items)):
                    raise ValueError('聊天回执格式无效')
                self._received = dict.fromkeys(items)
            if key in self._received:
                return False
            receipts = {**self._received, key: None}
            if len(receipts) > 1024:
                del receipts[next(iter(receipts))]
            unsaved = self._unsaved + 1
            # Keep write commands durable before invoking any controls. Read receipts can batch.
            if persist or unsaved >= 32:
                self._write_receipts(receipts)
                unsaved = 0
            self._received, self._unsaved = receipts, unsaved
        return True

    def _write_receipts(self, receipts):
        path = within_project(self.receipts, self.service.workspace_dir)
        write_json(path, list(receipts), compact=True)

    def flush(self):
        with self._lock:
            if self._unsaved:
                self._write_receipts(self._received)
                self._unsaved = 0

    def dispatch(self, request, policy):
        actor = sha256((request.provider + '\0' + request.user).encode()).hexdigest()[:24]
        source = 'bot:' + actor
        action = 'bot.denied'
        try:
            if not _approved(request, policy):
                self.service.audit.record(source, action, status=403)
                return Reply(403)
            command, args = parse_command(request.text)
            action = 'bot.' + command
            if not self._claim(request, persist=command in _CONTROL_COMMANDS):
                return Reply(208)
            self.service.audit.record(source, action, status=202)
            return self._execute(command, args)
        except OperatorOptionsDenied:
            self._audit_failure(source, action, 403)
            return Reply(403, '此操作未获授权。')
        except (KeyError, ValueError) as error:
            self._audit_failure(source, action, 400)
            return Reply(400, (str(error)[:200] or '请求参数无效').strip("'"))
        except (RuntimeError, OSError, AttributeError, TypeError):
            self._audit_failure(source, action, 503)
            return Reply(503, '控制台暂时无法执行命令。')

    def _audit_failure(self, source, action, status):
        try:
            self.service.audit.record(source, action, status=status)
        except (OSError, ValueError):
            logger.warning('无法写入聊天命令审计')

    def _device(self, items, supplied=''):
        active = [row for row in items if row['enabled']]
        alias = supplied.strip().casefold()
        if not alias:
            devices = active
        else:
            devices = [row for row in items if alias in (row['id'].casefold(), row['name'].casefold())]
            if not devices:
                if re.fullmatch('[1-9][0-9]{0,2}', alias) and int(alias) <= len(active):
                    return active[int(alias) - 1]
                devices = [row for row in active if alias in row['id'].casefold() or alias in row['name'].casefold()]
        if len(devices) != 1:
            raise ValueError('请提供唯一的模拟器名称、ID 或启用设备序号')
        return devices[0]

    def _overview(self, devices):
        states = {'idle': '空闲', 'running': '运行', 'paused': '暂停', 'error': '异常', 'maintenance_wait': '等待开服'}
        lines = []
        for row in devices[:32]:
            status = row['worker']
            active = status.get('current_item') or {}
            task = active.get('task_name')
            phase = states.get(status['state'], status['state'])
            line = f"{row['name']} · {phase} · 待跑 {row['pending_count']}"
            if task:
                line += f" · {task} {active.get('completed', 0)} / {active.get('times') or '—'}"
            lines.append(line[:190])
        return '\n'.join(lines)[:3300] or '当前没有已连接的模拟器。'

    def _digest(self, devices, *, pending=False):
        rows = []
        for device in devices[:16]:
            for account in list(device.get('accounts') or ('',))[:8]:
                try:
                    if pending:
                        count = len(self.service.list_pending_journals(device['id'], account))
                        line = f'{count} 条待核对记录'
                    else:
                        report = self.service.resource_digest(device['id'], account_id=account)
                        line = f"{report['wins']} 胜 · {report['losses']} 负 · {report['seconds'] // 60} 分钟"
                    rows.append(f"{device['name']}{' / ' + account if account else ''} · {line}")
                except (OSError, ValueError, KeyError):
                    rows.append(f"{device['name']} · 记录暂不可用")
        return '\n'.join(rows)[:3300] or '当前没有可巡检的设备。'

    def _execute(self, name, args):
        from .console.mcp_api import execute

        service = self.service
        devices = service.list_devices()
        if name == 'status':
            return Reply(200, self._overview(devices), controls=True)
        if name in ('digest', 'pending'):
            return Reply(200, self._digest(devices, pending=name == 'pending'))
        if name in ('pause', 'resume', 'skip', 'stop'):
            if args:
                getattr(service, name + '_device')(self._device(devices, args[0])['id'])
            else:
                getattr(service, name + '_all')()
            return Reply(200, '控制台已收到操作。')
        if name == 'run':
            if len(args) >= 2 and not re.fullmatch(r'[1-9]\d{0,2}', args[1]):
                raise OperatorOptionsDenied('任务次数必须是数字，禁止传入其他选项')
            times = int(args[1]) if len(args) >= 2 else None
            if times is not None and times > 500:
                raise ValueError('聊天命令每次最多加入 500 场')
            device = self._device(devices, args[2] if len(args) == 3 else '')
            if not device['enabled']:
                raise ValueError('设备已禁用')
            added = execute(service, 'enqueue_task', {'device_id': device['id'], 'task': args[0], 'times': times})
            try:
                service.start_device(device['id'])
            except (OSError, ValueError, RuntimeError):
                return Reply(200, f"已加入队列 · {added['task_name']}。设备暂未启动。")
            return Reply(200, f"已加入队列 · {added['task_name']}。")
        if name == 'shot':
            toggle = args.pop() if args and args[-1] in ('fresh=true', 'fresh=false') else 'fresh=true'
            if len(args) > 1:
                raise ValueError('请使用 /shot [模拟器] [fresh=false]')
            device = self._device(devices, args[0] if args else '')
            image, age = _shot(service, device['id'], fresh=toggle == 'fresh=true')
            title = device['name'] if age is None else f"{device['name']} · 截图于 {int(age)} 秒前"
            return Reply(200, title, image, age_seconds=age)
        device = self._device(devices, args[0] if args else '')
        if name == 'queue':
            entries = service.get_queue(device['id'])
            return Reply(200, '\n'.join(f"{row['task_name']} · {row['status']}" for row in entries[:40])[:3300] or '当前队列为空。')
        if name == 'dismiss-hold':
            hold = device.get('manual_hold')
            if not hold:
                return Reply(200, '当前没有待解除的挂起。')
            service.dismiss_manual_hold(device['id'], hold['run_id'])
            return Reply(200, '已解除挂起。')
        raise OperatorOptionsDenied('不支持此聊天命令')


def _validate_policy(provider, config):
    if not isinstance(config, dict) or config.keys() - (COMMON_FIELDS | CONFIG_FIELDS[provider]):
        raise ValueError('聊天机器人包含无效字段')
    if type(config.get('enabled', False)) is not bool:
        raise ValueError('启用状态无效')
    for key in ('allowed_chat_ids', 'allowed_user_ids'):
        ids = config.get(key, [])
        if not isinstance(ids, list) or len(ids) > 100 or any(not isinstance(v, str) or not _REMOTE_ID.fullmatch(v) for v in ids):
            raise ValueError('请填写平台提供的白名单 ID')
    for key in CONFIG_FIELDS[provider]:
        value = config.get(key, '')
        if not isinstance(value, str) or len(value) > 256 or any(ord(c) < 32 for c in value):
            raise ValueError('聊天机器人凭据格式无效')
    if config.get('card_template_id') and not re.fullmatch(r'[A-Za-z0-9_.-]{1,160}', config['card_template_id']):
        raise ValueError('钉钉卡片模板 ID 无效')
    if config.get('enabled'):
        if not config.get('allowed_user_ids') and (provider != 'telegram' or not config.get('allowed_chat_ids')):
            raise ValueError('启用聊天机器人前请配置白名单')
        if provider == 'telegram':
            if not re.fullmatch(r'\d{4,18}:[A-Za-z0-9_-]{20,100}', config.get('token', '')):
                raise ValueError('请填写有效的 Telegram Bot Token')
        elif not config.get('app_id') or not config.get('secret_key'):
            raise ValueError('请填写平台 App ID 和应用密钥')
    return config


class RemoteBots:
    def __init__(self, service, connectors=None):
        self.service = service
        self.path = Path(service.workspace_dir) / '.maaplus/console/remote-bots.json'
        self.commands = BotCommands(service)
        if connectors is None:
            from .bot_transports import CONNECTORS
            connectors = CONNECTORS
        self.connectors = connectors
        self._lock = RLock()
        self._stopping = Event()
        self._running = {}
        self._restart_requested = set()
        self._vault_locked = False
        self._configuration_error = ''
        try:
            self.channels = self._read()
        except vault.VaultLocked:
            self._vault_locked, self.channels = True, {}
        except (ValueError, OSError):
            self._configuration_error, self.channels = '聊天机器人设置无法读取', {}

    def _read(self):
        path = within_project(self.path, self.service.workspace_dir)
        if path.is_file() and path.stat().st_size > 512 * 1024:
            raise ValueError('聊天机器人设置超过限制')
        data, _ = vault.unwrap(read_json(path, {}))
        channels = data.get('channels', {})
        if not isinstance(channels, dict) or set(channels) - set(PROVIDERS):
            raise ValueError('聊天机器人设置无效')
        return {key: _validate_policy(key, opts) for key, opts in channels.items()}

    def status(self):
        with self._lock:
            return {'vault_locked': self._vault_locked, 'error': self._configuration_error,
                    'channels': {key: {
                        **{field: value for field, value in self.channels.get(key, {}).items() if field not in SECRET_FIELDS},
                        **{'has_' + field: bool(self.channels.get(key, {}).get(field)) for field in CONFIG_FIELDS[key] & SECRET_FIELDS},
                        'running': bool((running := self._running.get(key)) and not running[0].is_set() and running[1].is_alive()),
                    } for key in PROVIDERS}}

    def configure(self, provider, payload):
        if provider not in PROVIDERS or not isinstance(payload, dict):
            raise ValueError('未知聊天机器人平台')
        with self._lock:
            reset = payload.get('reset_vault', False)
            if type(reset) is not bool or self._vault_locked and not reset:
                raise ValueError(vault.LOCKED_MESSAGE)
            changes = {field: value for field, value in payload.items() if field != 'reset_vault'}
            current = self.channels.get(provider, {})
            patch = {field: value for field, value in changes.items() if not (field in SECRET_FIELDS and value == '')}
            config = _validate_policy(provider, {**current, **patch})
            channels = {**self.channels, provider: config}
            write_json(within_project(self.path, self.service.workspace_dir), vault.wrap({'channels': channels}))
            self.channels, self._vault_locked, self._configuration_error = channels, False, ''
            if current != config and (running := self._running.get(provider)):
                self._restart_requested.add(provider)
                running[0].set()
            self._start_ready()
            return self.status()

    def _dispatch(self, provider, stop, incoming, respond):
        with self._lock:
            if stop.is_set() or self._stopping.is_set():
                return
            policy = self.channels.get(provider, {})
        result = self.commands.dispatch(incoming, policy)
        if result.text and not stop.is_set():
            try:
                respond(result)
            except (OSError, ValueError, RuntimeError):
                logger.warning('聊天机器人 %s 无法返回响应', provider)

    def _supervise(self, provider, config, stop):
        inbox = Queue(maxsize=64)

        def accept(incoming, respond):
            if not stop.is_set() and incoming.text.startswith('/'):
                try:
                    inbox.put_nowait((incoming, respond))
                except Full:
                    logger.warning('聊天机器人 %s 指令队列已满', provider)

        def consume():
            while not stop.is_set():
                try:
                    incoming, respond = inbox.get(timeout=.25)
                except Empty:
                    continue
                self._dispatch(provider, stop, incoming, respond)

        consumer = Thread(target=consume, daemon=True, name='yys-bot-command-' + provider)
        consumer.start()
        delay = _RETRY_SECONDS
        try:
            while not stop.is_set():
                started = monotonic()
                try:
                    self.connectors[provider](config, stop, accept)
                except (OSError, ValueError, RuntimeError, ImportError) as error:
                    logger.warning('聊天机器人 %s 暂无法连接（%s）', provider, type(error).__name__)
                    if isinstance(error, ImportError):
                        break
                if monotonic() - started >= _STABLE_CONNECTION_SECONDS:
                    delay = _RETRY_SECONDS
                if stop.wait(delay):
                    break
                delay = min(_MAX_RETRY_SECONDS, delay * 2)
        finally:
            stop.set()
            consumer.join(timeout=.4)
            with self._lock:
                if provider in self._running and self._running[provider][0] is stop:
                    self._running.pop(provider)
                    if provider in self._restart_requested:
                        self._restart_requested.remove(provider)
                        self._start_ready()

    def _start_ready(self):
        if self._stopping.is_set():
            return
        for provider, config in self.channels.items():
            if not config.get('enabled') or provider in self._running:
                continue
            stop = Event()
            thread = Thread(target=self._supervise, args=(provider, dict(config), stop), daemon=True,
                            name=f'yys-bot-{provider}')
            self._running[provider] = (stop, thread)
            thread.start()

    def start(self):
        with self._lock:
            self._start_ready()

    def close(self):
        self._stopping.set()
        with self._lock:
            running = list(self._running.values())
        for stop, _ in running:
            stop.set()
        for _, thread in running:
            thread.join(timeout=.3)
        try:
            self.commands.flush()
        except (OSError, ValueError):
            logger.warning('无法保存聊天命令回执')
