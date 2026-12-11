"""Local, content-approved event packages. Their only capabilities are the declarations below."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
from base64 import b64decode
from binascii import Error as Base64Error
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock

from PIL import Image

try:
    import tomllib
except ModuleNotFoundError:  # project supports Python 3.10
    import tomli as tomllib

from .atomic_io import atomic_write_bytes, atomic_write_text
from .settings import valid_preset_reference


_ID = re.compile(r'[a-z][a-z0-9_-]{0,47}\Z')
_ASSET = re.compile(r'[a-zA-Z0-9_][a-zA-Z0-9_-]{0,63}\.png\Z')
_LOCK = RLock()
_MAX_SPEC = 48 * 1024
_MAX_PNG = 1024 * 1024
_JOURNAL_LIMIT = 1024 * 1024
_MARKERS = {'title', 'entry_title', 'entry', 'challenge', 'preset_entry', 'locked', 'unlocked', 'settlement',
            'failure', 'no_tickets', 'limit', 'fatigue'}
_HOOKS = {'on_task_finished', 'on_failure_report'}
_RESERVED = {'aux', 'con', 'nul', 'prn', *(f'{p}{i}' for p in ('com', 'lpt') for i in range(1, 10))}


def event_id(value):
    if not isinstance(value, str) or not _ID.fullmatch(value) or value in _RESERVED:
        raise ValueError('活动 ID 仅支持小写字母开头的字母、数字、下划线及短横线')
    return value


def _fields(table, allowed, label):
    if not isinstance(table, dict) or set(table) - allowed:
        raise ValueError(f'{label} 含未支持的字段')
    return table


def _asset(name):
    if (not isinstance(name, str) or not _ASSET.fullmatch(name)
            or name.partition('.')[0].lower() in _RESERVED):
        raise ValueError('模板须为本活动目录中的 PNG 文件名')
    return name


def _local(base, *names):
    base = Path(base).resolve()
    candidate = base.joinpath(*names)
    resolved = candidate.resolve()
    if resolved != candidate or not resolved.is_relative_to(base):
        raise ValueError('活动目录或文件指向其他路径')
    return candidate


def _read(path, maximum):
    if not path.is_file():
        raise ValueError(f'活动文件不存在 {path.name}')
    with path.open('rb') as source:
        data = source.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError(f'活动文件超出大小限制 {path.name}')
    return data


@dataclass(frozen=True)
class Marker:
    roi: tuple
    text: str
    template: str
    threshold: float

    @classmethod
    def parse(cls, value):
        _fields(value, {'roi', 'text', 'template', 'threshold'}, '标记')
        text, template = value.get('text', ''), value.get('template', '')
        if not isinstance(text, str) or not isinstance(template, str) or bool(text) == bool(template):
            raise ValueError('每个标记须指定文本或模板之一')
        if text and (not text.strip() or len(text) > 64 or not text.isprintable()):
            raise ValueError('识别文本须为 1～64 个可显示字符')
        if template:
            _asset(template)
        roi = value.get('roi')
        if not isinstance(roi, list) or len(roi) != 4 or any(type(v) is not int for v in roi):
            raise ValueError('标记须提供 1280×720 内的 [x, y, w, h]')
        x, y, w, h = roi
        if min(x, y) < 0 or min(w, h) < 1 or x + w > 1280 or y + h > 720:
            raise ValueError('标记 ROI 超出画面')
        threshold = value.get('threshold', 0.88)
        if type(threshold) not in (int, float) or not 0.7 <= threshold <= 1:
            raise ValueError('识别阈值须在 0.7～1 之间')
        return cls(tuple(roi), text.strip(), template, threshold)


@dataclass(frozen=True)
class Event:
    id: str
    digest: str
    markers: dict
    images: dict
    preset: str
    timed_exit_ms: int
    max_runs: int
    adapters: dict
    hooks: dict

    def overview(self):
        return {'event_id': self.id, 'digest': self.digest, 'markers': sorted(self.markers),
                'templates': sorted(self.images), 'preset': self.preset, 'max_runs': self.max_runs,
                'timed_exit_ms': self.timed_exit_ms, 'adapters': self.adapters, 'hooks': self.hooks}


def _parse(identifier, raw, read_image):
    if len(raw) > _MAX_SPEC:
        raise ValueError('活动 TOML 过大')
    data = tomllib.loads(raw.decode('utf-8-sig'))
    _fields(data, {'schema_version', 'markers', 'preset', 'timed_exit_ms', 'max_runs', 'adapters', 'hooks'}, '活动规格')
    if type(data.get('schema_version')) is not int or data['schema_version'] != 1:
        raise ValueError('活动须指定 schema_version = 1')
    tables = _fields(data.get('markers'), _MARKERS, 'markers')
    if (not {'title', 'challenge', 'settlement'} <= tables.keys()
            or ('entry' in tables) != ('entry_title' in tables) or 'unlocked' in tables and 'locked' not in tables):
        raise ValueError('活动缺少必要的页面、入口或锁阵标记')
    markers = {name: Marker.parse(table) for name, table in tables.items()}
    preset = data.get('preset', '')
    if not isinstance(preset, str) or (preset and not valid_preset_reference(preset)):
        raise ValueError('活动队伍预设无效')
    duration, maximum = data.get('timed_exit_ms', 0), data.get('max_runs', 520)
    if type(duration) is not int or (duration != 0 and not 1000 <= duration <= 3600000):
        raise ValueError('限时退战须为 0 或 1000～3600000 毫秒')
    if type(maximum) is not int or not 1 <= maximum <= 10000:
        raise ValueError('活动次数上限须为 1～10000')
    adapters, hooks = data.get('adapters', {}), _fields(data.get('hooks', {}), _HOOKS, 'hooks')
    if not isinstance(adapters, dict) or len(adapters) > 8:
        raise ValueError('每个活动最多注册 8 个通知适配器')
    for name, kind in adapters.items():
        event_id(name)
        if kind not in ('trace', 'journal'):
            raise ValueError('通知适配器仅支持 trace 或 journal')
    for names in hooks.values():
        if (not isinstance(names, list) or len(names) > 8 or any(not isinstance(n, str) or n not in adapters for n in names)
                or len(set(names)) != len(names)):
            raise ValueError('事件钩子须引用已注册的通知适配器且不可重复')
    digest = hashlib.sha256(identifier.encode() + b'\x00' + raw)
    images = {}
    asset_names = sorted({m.template for m in markers.values() if m.template})
    if len(set(n.lower() for n in asset_names)) != len(asset_names):
        raise ValueError('模板文件名不可仅有大小写差异')
    for name in asset_names:
        image = read_image(name)
        if len(image) > _MAX_PNG:
            raise ValueError('活动模板过大')
        try:
            with Image.open(io.BytesIO(image)) as png:
                if png.format != 'PNG' or not (2 <= png.width <= 1280 and 2 <= png.height <= 720):
                    raise ValueError('模板必须为画面尺寸内的 PNG 图片')
                png.verify()
        except OSError as exc:
            raise ValueError(f'无效 PNG {name}') from exc
        digest.update(name.encode() + b'\x00' + hashlib.sha256(image).digest())
        images[name] = image
    return Event(identifier, digest.hexdigest(), markers, images, preset, duration, maximum, dict(adapters), dict(hooks))


class EventStore:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()

    def path(self, *names):
        return _local(self.workspace, '.maaplus', 'events', *names)

    def load(self, name):
        name = event_id(name)
        with _LOCK:
            override = self.path(name + '.toml')
            if override.is_file():
                return _parse(name, _read(override, _MAX_SPEC), lambda asset: _read(self.path(name, asset), _MAX_PNG))
            from .pack_format import PackStore

            pack = PackStore(self.workspace).active(name, kind='event')
            if pack is None:
                raise ValueError(f'活动文件不存在 {override.name}')
            return _parse(name, pack.assets['event.toml'], pack.assets.__getitem__)

    def install(self, name, payload):
        name = event_id(name)
        _fields(payload, {'toml', 'images'}, '上传包')
        source, images = payload.get('toml'), payload.get('images', {})
        if not isinstance(source, str) or not isinstance(images, dict) or len(images) > len(_MARKERS):
            raise ValueError('须上传活动 TOML 及其引用的 PNG')
        def decode(asset):
            value = images.get(asset)
            if not isinstance(value, str) or len(value) > (_MAX_PNG * 4 // 3 + 8):
                raise ValueError(f'缺少模板或模板过大 {asset}')
            try:
                return b64decode(value, validate=True)
            except (Base64Error, ValueError) as exc:
                raise ValueError(f'模板编码无效 {asset}') from exc
        raw = source.encode()
        pack = _parse(name, raw, decode)
        if set(images) != set(pack.images):
            raise ValueError('上传包包含未声明的模板')
        with _LOCK:
            base, target = self.path(), self.path(name)
            base.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(prefix='.install-', dir=base) as staging:
                incoming, previous = Path(staging) / 'incoming', Path(staging) / 'previous'
                incoming.mkdir()
                for filename, image in pack.images.items():
                    atomic_write_bytes(incoming / filename, image)
                self.path(name + '.approval').unlink(missing_ok=True)
                if target.exists():
                    if not target.is_dir():
                        raise ValueError('已有活动模板位置无效')
                    target.rename(previous)
                try:
                    incoming.rename(target)
                    atomic_write_bytes(self.path(name + '.toml'), raw)
                except BaseException:
                    if target.exists():
                        target.rename(incoming)
                    if previous.exists():
                        previous.rename(target)
                    raise
        return pack.overview()

    def catalog(self):
        with _LOCK:
            from .pack_format import PackStore

            entries = []
            names = {candidate.stem for candidate in self.path().glob('*.toml')}
            try:
                names.update(PackStore(self.workspace).installed(kind='event'))
            except (ValueError, OSError):
                pass  # An unrelated local draft remains available if the package cache is damaged.
            for name in sorted(names):
                try:
                    pack = self.load(name)
                    receipt = self.path(pack.id + '.approval')
                    entries.append({**pack.overview(), 'approved': receipt.is_file() and _read(receipt, 64) == pack.digest.encode()})
                except (ValueError, OSError):
                    continue
            return entries

    def remove(self, name, digest):
        with _LOCK:
            if not self.path(event_id(name) + '.toml').is_file():
                raise ValueError('社区活动须通过资源包管理回滚')
            pack = self.load(name)
            if digest != pack.digest:
                raise ValueError('活动已改变，请刷新后重试')
            base = self.path()
            with TemporaryDirectory(prefix='.delete-', dir=base) as staging:
                moved = []
                try:
                    for item in (self.path(name + '.approval'), self.path(name + '.toml'), self.path(name)):
                        if item.exists():
                            dest = Path(staging) / item.name
                            item.rename(dest)
                            moved.append((dest, item))
                except OSError:
                    for source, target in reversed(moved):
                        source.rename(target)
                    raise
        return {'removed': name}

    def approve(self, name, expected):
        with _LOCK:
            pack = self.load(name)
            if expected != pack.digest:
                raise ValueError('活动内容已变化，请先预览并核对当前 SHA-256')
            atomic_write_text(self.path(name + '.approval'), pack.digest)
        return pack.overview()

    def selected(self, settings):
        if not settings.plugins.event_id:
            return None
        if not settings.plugins.enabled:
            raise ValueError('须在配置中显式启用 plugins.enabled')
        with _LOCK:
            pack = self.load(settings.plugins.event_id)
            receipt = self.path(pack.id + '.approval')
            if not receipt.is_file() or _read(receipt, 64) != pack.digest.encode():
                raise ValueError('活动规格或模板尚未获得本机管理员审批')
        return PluginHost(self.workspace, pack)


@dataclass
class PluginHost:
    workspace: Path
    event: Event
    _adapters: dict = field(default_factory=dict, init=False)

    def __post_init__(self):
        for name, kind in self.event.adapters.items():
            self.register_notification_adapter(name, kind)

    def register_task(self, spec, config):
        from .handlers.declarative_event import DeclarativeEventHandler
        from .guards import OWN_CONFIRM_TASKS
        if spec.key != 'monthly' or spec.name not in OWN_CONFIRM_TASKS:
            raise ValueError('声明式活动仅可注册到任务自行确认的活动入口')
        return DeclarativeEventHandler(spec, config, self.event)

    def register_notification_adapter(self, name, kind):
        if self.event.adapters.get(name) != kind or kind not in ('trace', 'journal'):
            raise ValueError('未审批的通知适配器')
        self._adapters[name] = kind

    def _dispatch(self, hook, trace, status):
        # Only the event identity, run ID and status cross the hook boundary.
        for name in self.event.hooks.get(hook, ()):
            record = {'event_id': self.event.id, 'adapter': name, 'hook': hook,
                      'run_id': trace.run_id, 'status': status}
            try:
                if self._adapters[name] == 'trace':
                    trace.write('logic.step', task='每月活动', message=f'{self.event.id} 活动通知 {hook} · {status}', **record)
                else:
                    path = _local(self.workspace, '.maaplus', 'plugin-notifications', self.event.id + '.jsonl')
                    with _LOCK:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        if path.is_file() and path.stat().st_size >= _JOURNAL_LIMIT:
                            path.replace(_local(path.parent, path.name + '.previous'))
                        with path.open('a', encoding='utf-8') as out:
                            out.write(json.dumps(record, ensure_ascii=False) + '\n')
            except (OSError, ValueError):
                logging.getLogger(__name__).warning('无法保存活动通知 %s/%s', self.event.id, name, exc_info=True)

    def on_task_finished(self, trace, status):
        self._dispatch('on_task_finished', trace, status)

    def on_failure_report(self, trace):
        self._dispatch('on_failure_report', trace, 'failed')
