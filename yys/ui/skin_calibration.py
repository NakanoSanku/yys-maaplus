"""Calibrate click targets on courtyard, town and owned barrier skins."""
import base64
import json
import time
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import RLock

import numpy as np
from maaplus import Tick
from PIL import Image

from ..persistence import Journal, active_state_root
from .screens.courtyard.courtyard import CourtyardEntryUI


COURTYARD_LABELS = ('探索', '町中', '阴阳寮')
TOWN_LABELS = ('庭院', '百鬼夜行', '斗技', '町中武馆')
BARRIER_LABELS = ('结界卡', '式神育成')
LABELS = COURTYARD_LABELS + TOWN_LABELS + BARRIER_LABELS
BANNER = CourtyardEntryUI.灯笼文字
PROFILE_LOCK = RLock()


def banner_labels(tick):
    result = tick.match(BANNER)
    boxes = {}
    for hit in getattr(getattr(result, 'detail', None), 'filtered_results', ()):
        if hit.text in COURTYARD_LABELS:
            # An ambiguous label cannot be used as a click target.
            boxes[hit.text] = None if hit.text in boxes else tuple(hit.box)
    return {key: box for key, box in boxes.items() if box and min(box[2:]) > 0}


def _same_box(a, b):
    return all(abs(x-y) <= 4 for x, y in zip(a, b))


def _rgb_crop(image, box):
    x, y, w, h = box
    return image[y:y+h, x:x+w, 2::-1]


@lru_cache(maxsize=64)
def _profile_revision(path, second):
    try:
        stat = path.stat()
        return stat.st_ino, stat.st_mtime_ns, stat.st_size
    except OSError:
        return ()


def _decode(entry):
    if not isinstance(entry, dict):
        return None
    try:
        box = tuple(entry['box'])
        if len(box) != 4 or any(type(n) is not int for n in box):
            return None
        x, y, w, h = box
        if min(x, y) < 0 or min(w, h) <= 0 or x+w > 1280 or y+h > 720:
            return None
        with Image.open(BytesIO(base64.b64decode(entry['png'], validate=True))) as png:
            if png.size != (w, h):
                return None
            crop = np.asarray(png.convert('RGB'), dtype=np.int16)
        threshold = entry.get('threshold')
        if threshold is not None and (type(threshold) not in (int, float) or not .70 <= threshold <= 1):
            return None
        if crop.std() >= 15:
            return box, crop, threshold
    except (OSError, KeyError, TypeError, ValueError):
        return None


@lru_cache(maxsize=32)
def _decoded_profile(path, revision):
    if not revision:
        return {}
    try:
        entries = Journal('skin_profile', path.parent).read().get('labels', {})
        return {key: data for key in LABELS if (data := _decode(entries.get(key)))}
    except (OSError, ValueError, AttributeError):
        return {}


def _matching_box(image, entry):
    if entry is None:
        return None
    box, crop, threshold = entry
    sample = _rgb_crop(image, box)
    if threshold is None:
        matched = np.abs(crop - sample).mean() <= 6
    else:
        a = crop - crop.mean()
        b = sample - sample.mean()
        norm = float(np.linalg.norm(a) * np.linalg.norm(b))
        matched = norm > 0 and (a * b).sum() / norm >= threshold - 1e-12
    return box if matched else None


@lru_cache(maxsize=12)
def _decoded_package_label(raw, label):
    return _decode(json.loads(raw)['labels'].get(label))


def _package_box(image, label, state_root):
    from ..pack_format import PackStore

    workspace = Path.cwd()
    if state_root is not None:
        workspace = next((folder.parent for folder in state_root.parents if folder.name == '.maaplus'), state_root)
    matched = set()
    try:
        for record in PackStore(workspace).records(kind='skin'):
            if record.pack:
                entry = _decoded_package_label(record.pack.assets['skin.json'], label)
                if box := _matching_box(image, entry):
                    matched.add(box)
    except (OSError, ValueError, RuntimeError):
        return None
    return matched.pop() if len(matched) == 1 else None


def _profile_box(image, label):
    path = Journal('skin_profile').path
    profile = _decoded_profile(path, _profile_revision(path, int(time.monotonic())))
    return _matching_box(image, profile.get(label)) or _package_box(image, label, active_state_root())


def calibrated_label_box(tick, label):
    image = getattr(tick, 'image', None)
    if label in LABELS and isinstance(image, np.ndarray) and image.shape[:2] == (720, 1280):
        return _profile_box(image, label)


def invalidate_skin_profiles():
    _profile_revision.cache_clear()
    _decoded_profile.cache_clear()
    _decoded_package_label.cache_clear()


def click_courtyard_label(tick, label='探索'):
    if not isinstance(getattr(tick, 'image', None), np.ndarray):
        return False
    box = calibrated_label_box(tick, label)
    if box:
        return tick.click_area(box)
    box = banner_labels(tick).get(label)
    previous = tick.state.pop('courtyard_label_observation', None)
    if box is None:
        return False
    if previous and previous[0] is not tick.image and previous[1] == label and _same_box(previous[2], box):
        return tick.click_area(box)
    tick.state['courtyard_label_observation'] = (tick.image, label, box)
    return False


def calibrate(capture, state_root, *, resource_loader=None):
    from ..bootstrap import QueueResourceCache
    from ..diagnostics import _inspection_image, image_runtime
    from ..navigation import LANTERNS, Scene, create_navigator
    from ..settings import Settings
    from . import locator, matching_keys
    from .screens.courtyard.town import TownUI
    from .screens.guild.barrier import BarrierUI

    targets = {
        Scene.TOWN: {
            '庭院': (TownUI.庭院路标, TownUI.庭院路标文字, TownUI.町中返回),
            '百鬼夜行': (TownUI.百鬼夜行招牌,),
            '斗技': (TownUI.斗技灯笼,),
            '町中武馆': (TownUI.町中武馆招牌,),
        },
        Scene.BARRIER: {
            '结界卡': (BarrierUI.结界卡入口, BarrierUI.结界卡文字),
            '式神育成': (BarrierUI.式神育成界面, BarrierUI.式神育成文字),
        },
    }

    with image_runtime(compact=True, resource_loader=resource_loader or QueueResourceCache()) as runtime:
        frames = []
        scene = None
        navigator = create_navigator(Settings())
        for index in range(2):
            if index:
                time.sleep(.15)
            frame = _inspection_image(capture())
            if frame is None:
                raise ValueError('需要横屏 16:9 截图')
            tick = Tick(runtime, frame)
            runtime.observe_frame(frame, '校准皮肤')
            detected = navigator.detect(tick)
            if detected not in (Scene.COURTYARD, Scene.TOWN, Scene.BARRIER) or (index and detected is not scene):
                raise ValueError('请停在同一庭院、町中或自己的结界主画面后重试')
            scene = detected
            if scene is Scene.COURTYARD:
                labels = banner_labels(tick)
                if '探索' not in labels and (key := next(matching_keys(tick, '庭院灯笼', LANTERNS), None)):
                    hit = tick.match(locator('庭院灯笼', key))
                    if hit and hit.box:
                        labels['探索'] = tuple(hit.box)
            else:
                labels = {}
                for label, markers in targets[scene].items():
                    if box := next((hit.box for marker in markers if (hit := tick.match(marker)) and hit.box), None):
                        labels[label] = tuple(box)
            frames.append((frame, labels))
    first, (image, last) = frames[0][1], frames[1]
    entries = {}
    for key, box in last.items():
        if key in first and _same_box(first[key], box):
            png = BytesIO()
            Image.fromarray(_rgb_crop(image, box)).save(png, format='PNG')
            entries[key] = {'box': list(box), 'png': base64.b64encode(png.getvalue()).decode('ascii')}
    if not entries:
        raise ValueError('两帧均未识别到位置稳定的标定目标')
    profile = Journal('skin_profile', root=state_root)
    with PROFILE_LOCK:
        profile.write({'labels': {**profile.read().get('labels', {}), **entries}})
        invalidate_skin_profiles()
    return {'labels': list(entries)}


def _edges(rgb):
    gray = np.asarray(Image.fromarray(rgb).convert('L').resize(
        (rgb.shape[1] // 2, rgb.shape[0] // 2), Image.Resampling.BILINEAR), dtype=np.float32)
    dy, dx = np.gradient(gray)
    return np.hypot(dx, dy)


@lru_cache(maxsize=1)
def _arrow_shape():
    from ..bootstrap import RESOURCE
    from . import locator
    marker = locator('返回', '默认返回')
    with Image.open(RESOURCE / 'image' / marker.template[0]) as png:
        edge = _edges(np.asarray(png.convert('RGB')))
    edge -= edge.mean()
    return edge / np.linalg.norm(edge)


def battle_arrow(image):
    if not isinstance(image, np.ndarray) or image.shape[:2] != (720, 1280):
        return None
    shape = _arrow_shape()
    h, w = shape.shape
    windows = np.lib.stride_tricks.sliding_window_view(_edges(image[:150, :150, 2::-1]), (h, w))
    norms = windows.std(axis=(-2, -1)) * np.sqrt(w*h)
    scores = np.einsum('ijxy,xy->ij', windows, shape) / np.maximum(norms, 1)
    y, x = np.unravel_index(scores.argmax(), scores.shape)
    best = scores[y, x]
    scores[max(0,y-h//2):y+h//2+1, max(0,x-w//2):x+w//2+1] = -1
    if best >= .68 and best - scores.max() >= .06:
        return int(2*x), int(2*y), int(2*w), int(2*h)
    return None


def click_battle_arrow(tick):
    state = getattr(tick, 'state', None)
    if state is None:
        return False
    deadline = state.get('await_shape_exit_dialog')
    if deadline and deadline > time.monotonic():
        return False
    state.pop('await_shape_exit_dialog', None)
    box = battle_arrow(getattr(tick, 'image', None))
    pending = state.pop('battle_arrow_observation', None)
    if box:
        if pending and pending[0] is not tick.image and _same_box(box, pending[1]) and tick.click_area(box):
            state['await_shape_exit_dialog'] = time.monotonic() + 5
            return True
        state['battle_arrow_observation'] = (tick.image, box)
    return False
