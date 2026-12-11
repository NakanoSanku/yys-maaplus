"""Short-lived operator recordings and exports of observed, normalized game frames."""
from base64 import b64encode
from dataclasses import dataclass, field
from io import BytesIO
import json
from pathlib import Path
import tempfile
from threading import RLock
from time import monotonic, sleep
from uuid import uuid4
from zipfile import ZIP_STORED, ZipFile

import numpy as np
from PIL import Image, ImageFilter

from ..assets import SOURCE_ROOT
from ..frame_stability import wait_for_stable_frame
from ..paths import within_project
from ..plugins import EventStore, event_id
from .device_input import DeviceInputConflict, TapInput
from .studio_tools import observed_image

ROLES = ('title', 'entry', 'entry_title', 'challenge', 'settlement', 'no_tickets',
         'locked', 'unlocked', 'failure', 'limit', 'fatigue', 'preset_entry')
DEFAULT_SETTLE_MS = 1800
MAX_SETTLE_MS = 5000
MAX_TEMPLATE_WIDTH, MAX_TEMPLATE_HEIGHT = 220, 110


def checked_box(box):
    if (not isinstance(box, list) or len(box) != 4 or any(type(v) is not int for v in box)
            or min(box[:2]) < 0 or min(box[2:]) < 2 or box[0] + box[2] > 1280 or box[1] + box[3] > 720):
        raise ValueError('选框须在 1280 × 720 画面内')
    return list(box)


def encode(image):
    buff = BytesIO()
    image.save(buff, 'PNG')
    return buff.getvalue()


def crop(image, box):
    x, y, w, h = box
    return image.crop((x, y, x + w, y + h))


def _edge_bounds(mask):
    pending = set(zip(*np.nonzero(mask)))
    while pending:
        y, x = seed = pending.pop()
        bounds = [x, y, x + 1, y + 1]
        stack = [seed]
        while stack:
            y, x = stack.pop()
            bounds = [min(bounds[0], x), min(bounds[1], y), max(bounds[2], x + 1), max(bounds[3], y + 1)]
            for point in ((y - 1, x), (y, x - 1), (y + 1, x), (y, x + 1)):
                if point in pending:
                    pending.remove(point)
                    stack.append(point)
        yield tuple(map(int, bounds))


def _fit_axis(start, end, minimum, maximum, limit):
    length = min(maximum, max(minimum, end - start))
    origin = max(0, min((start + end - length) // 2, limit - length))
    return origin, length


def suggest(image, x, y):
    # Use connecting edges in the click neighbourhood, including boundaries around text-heavy buttons.
    origin_x, origin_y = max(0, x - MAX_TEMPLATE_WIDTH), max(0, y - MAX_TEMPLATE_HEIGHT)
    patch = image.crop((origin_x, origin_y, min(1280, x + MAX_TEMPLATE_WIDTH + 1),
                        min(720, y + MAX_TEMPLATE_HEIGHT + 1)))
    pixels = np.asarray(patch.convert('RGB'), dtype=np.int16)
    edge_x = np.abs(np.diff(pixels, axis=1, prepend=pixels[:, :1])).max(axis=2)
    edge_y = np.abs(np.diff(pixels, axis=0, prepend=pixels[:1])).max(axis=2)
    strength = np.maximum(edge_x, edge_y)
    threshold = max(18, np.percentile(strength, 88))
    edges = Image.fromarray(((strength >= threshold) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    candidates = []
    for left, top, right, bottom in _edge_bounds(np.asarray(edges)):
        width, height = right - left, bottom - top
        if not (6 <= width <= MAX_TEMPLATE_WIDTH + 5 and 6 <= height <= MAX_TEMPLATE_HEIGHT + 5):
            continue
        left, top, right, bottom = left + origin_x, top + origin_y, right + origin_x, bottom + origin_y
        distance = max(left - x, x - right, 0) + max(top - y, y - bottom, 0)
        if distance <= 18:
            candidates.append((distance, -width * height, left, top, right, bottom))
    _, _, left, top, right, bottom = min(candidates, default=(0, 0, x, y, x + 1, y + 1))
    left, width = _fit_axis(min(x, left), max(x + 1, right), 32, MAX_TEMPLATE_WIDTH, 1280)
    top, height = _fit_axis(min(y, top), max(y + 1, bottom), 24, MAX_TEMPLATE_HEIGHT, 720)
    margin_x, margin_y = max(20, min(48, width // 3)), max(16, min(32, height // 3))
    roi_x, roi_y = max(0, left - margin_x), max(0, top - margin_y)
    return [left, top, width, height], [roi_x, roi_y,
        min(1280, left + width + margin_x) - roi_x, min(720, top + height + margin_y) - roi_y]


@dataclass
class Step:
    role: str
    point: list
    box: list
    roi: list
    before: bytes
    after: bytes | None
    warning: str = ''

    def view(self):
        return {'role': self.role, 'point': self.point, 'box': self.box, 'roi': self.roi,
                'has_after': self.after is not None, 'warning': self.warning}


@dataclass
class Session:
    device: str
    key: str = field(default_factory=lambda: uuid4().hex)
    updated: float = field(default_factory=monotonic)
    steps: list = field(default_factory=list)
    requests: dict = field(default_factory=dict)
    fixture_exports: dict = field(default_factory=dict)
    recording: bool = False
    def view(self):
        return {'id': self.key, 'device_id': self.device, 'steps': [step.view() for step in self.steps]}


class Recorder:
    def __init__(self, service, *, delay=sleep):
        self.service = service
        self.lock = RLock()
        self.sessions = {}
        self.delay = delay

    def _view(self, session):
        return {**session.view(), 'repository_export': self._in_checkout()}

    def _in_checkout(self):
        return (SOURCE_ROOT / '.git').exists() and (SOURCE_ROOT / 'tests/fixtures/live').is_dir()

    def begin(self, device):
        self.service._ensure_device(device)
        with self.lock:
            now = monotonic()
            self.sessions = {k: s for k, s in self.sessions.items() if s.recording or now - s.updated < 900}
            for active in self.sessions.values():
                if active.device == device:
                    return self._view(active)
            if len(self.sessions) >= 4:
                raise ValueError('已有四个设备正在录制，请先结束其中一个')
            session = Session(device)
            self.sessions[session.key] = session
            return self._view(session)

    def get(self, device, key):
        session = self.sessions.get(key)
        if not session or session.device != device or monotonic() - session.updated >= 900:
            raise KeyError('录制已结束或过期')
        session.updated = monotonic()
        return session

    def record(self, device, key, payload, *, on_input=None):
        with self.lock:
            session = self.get(device, key)
            token, role = payload.get('request_id'), payload.get('role')
            x, y = payload.get('x'), payload.get('y')
            send = payload.get('send_input', False)
            settle_ms = payload.get('settle_ms', DEFAULT_SETTLE_MS if send else 0)
            if (not isinstance(token, str) or not 1 <= len(token) <= 64 or role not in ROLES or
                    type(send) is not bool or type(x) is not int or type(y) is not int or
                    not 0 <= x < 1280 or not 0 <= y < 720 or not isinstance(payload.get('captured_at'), str)):
                raise ValueError('请选择画面上的位置及标点用途')
            if type(settle_ms) is not int or not 0 <= settle_ms <= MAX_SETTLE_MS:
                raise ValueError(f'过渡等待须为 0–{MAX_SETTLE_MS} 毫秒')
            if send and payload.get('confirm_input') is not True:
                raise ValueError('请确认将点击发送到游戏')
            if token in session.requests:
                if session.requests[token] is None:
                    raise DeviceInputConflict('上一次操作仍在等待后帧，请核对游戏画面')
                return self._view(session)
            if session.recording:
                raise DeviceInputConflict('请等待当前操作取得稳定后帧')
            if len(session.requests) >= 12:
                raise ValueError('每段录制最多 12 次操作')
            before = observed_image(self.service, device, payload['captured_at'])
            box, roi = suggest(before, x, y)
            original = encode(before)
            # Reserve before any external input so an interrupted request cannot repeat the click.
            session.requests[token] = None
            session.recording = True

        stamp = payload['captured_at']
        attempted = False

        def capture():
            nonlocal stamp
            try:
                result = self.service.capture_screenshot(device)
                current = result.get('captured_at')
                if result.get('captured') is False or not current or current == stamp:
                    return None
                image = observed_image(self.service, device, current)
            except (ValueError, RuntimeError, OSError):
                return None
            stamp = current
            return image

        def mark_attempted():
            nonlocal attempted
            attempted = True
            if on_input is not None:
                on_input()

        try:
            after, warning = original, ''
            if send:
                try:
                    self.service.send_device_input(device, TapInput((x, y)), expected_frame=stamp,
                                                   on_attempt=mark_attempted)
                    after = encode(wait_for_stable_frame(capture, settle_seconds=settle_ms / 1000, delay=self.delay))
                except (ValueError, RuntimeError, OSError) as error:
                    if not attempted:
                        raise
                    after, warning = None, f'点击已尝试发送，未取得稳定后帧，请核对游戏画面（{error}）'
            step = Step(role, [x, y], box, roi, original, after, warning)
            with self.lock:
                session.steps.append(step)
                session.requests[token] = len(session.steps) - 1
                session.updated = monotonic()
                return self._view(session)
        finally:
            with self.lock:
                if not attempted and session.requests[token] is None:
                    del session.requests[token]
                session.recording = False

    def edit(self, device, key, index, payload):
        with self.lock:
            session = self.get(device, key)
            if not 0 <= index < len(session.steps) or payload.get('role') not in ROLES:
                raise ValueError('录制步骤不存在或标点用途无效')
            box, roi = checked_box(payload.get('box')), checked_box(payload.get('roi'))
            x, y, w, h = box
            a, b, rw, rh = roi
            if a > x or b > y or x+w > a+rw or y+h > b+rh:
                raise ValueError('搜索范围须包含完整模板')
            step = session.steps[index]
            step.role, step.box, step.roi = payload['role'], box, roi
            return self._view(session)

    def export(self, device, key, name, kind, target='workspace'):
        name = event_id(name)
        with self.lock:
            session = self.get(device, key)
            if session.recording:
                raise DeviceInputConflict('请等待当前操作取得稳定后帧')
            steps = session.steps
            if not steps:
                raise ValueError('请先记录画面')
            if kind == 'event':
                roles = {s.role for s in steps}
                if not {'title', 'challenge', 'settlement'} <= roles or len(roles) != len(steps):
                    raise ValueError('活动包须包含标题、挑战和结算标志，且每种标志只能出现一次')
                lines, images = ['schema_version = 1'], {}
                for step in steps:
                    asset = step.role + '.png'
                    with Image.open(BytesIO(step.before)) as frame:
                        images[asset] = b64encode(encode(crop(frame, step.box))).decode('ascii')
                    lines.extend((f'[markers.{step.role}]', f'roi = {json.dumps(step.roi)}',
                                  f'template = "{asset}"', 'threshold = 0.90'))
                store = EventStore(self.service.workspace_dir)
                if any(item['event_id'] == name for item in store.catalog()):
                    raise ValueError('此活动编号已存在，请另取名称')
                return store.install(name, {'toml': '\n'.join(lines), 'images': images})
            if kind != 'fixture':
                raise ValueError('未知的导出类型')
            if target == 'workspace':
                root = Path(self.service.workspace_dir)
                parent = within_project(root / '.maaplus/recordings', root)
            elif target == 'repository' and self._in_checkout():
                root = SOURCE_ROOT
                parent = within_project(root / 'tests/fixtures/drafts', root)
            else:
                raise ValueError('当前环境无法导出到此位置')
            parent.mkdir(parents=True, exist_ok=True)
            destination = within_project(parent / name, parent)
            if destination.exists():
                raise ValueError('同名 Fixture 已存在，请使用新的场景编号')
            with tempfile.TemporaryDirectory(dir=parent) as temporary:
                staging = Path(temporary) / name
                staging.mkdir()
                manifest = {}
                for i, step in enumerate(steps, 1):
                    for phase, pixels in [('before', step.before), ('after', step.after)]:
                        if pixels is None:
                            continue
                        filename = f'{i:02}-{phase}.png'
                        (staging / filename).write_bytes(pixels)
                        manifest[filename] = {'scene': name, 'review': '录制草稿，待实拍复核',
                            'locators': ({step.role: {'hit': True, 'box': step.box}} if phase == 'before' else {}),
                            'recording': {'phase': phase, 'point': step.point, 'roi': step.roi}}
                (staging / 'expected.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')
                staging.rename(destination)
            session.fixture_exports[name] = (destination, ('expected.json', *manifest))
            return {'scene': name, 'path': destination.relative_to(root).as_posix(),
                    'frames': len(manifest), 'target': target}

    def fixture_zip(self, device, key, name):
        name = event_id(name)
        with self.lock:
            exported = self.get(device, key).fixture_exports.get(name)
        if exported is None:
            raise KeyError('当前录制未导出此回归样本')
        directory, filenames = exported
        if directory.resolve() != directory:
            raise ValueError('导出的回归样本目录已变更')
        output = BytesIO()
        with ZipFile(output, mode='w', compression=ZIP_STORED) as archive:
            for filename in filenames:
                path = directory / filename
                if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 * 1024**2:
                    raise ValueError('导出的回归样本文件无效或已变更')
                archive.write(path, f'{name}/{filename}')
        return output.getvalue()
