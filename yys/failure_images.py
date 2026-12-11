"""Keep representative original screenshots for the ordinary on-failure policy."""
from collections import defaultdict, OrderedDict
from dataclasses import dataclass, field
from hashlib import sha256
import json
import logging
from threading import Lock
from weakref import ReferenceType, ref

import numpy as np
from maaplus.debug import Debug
from PIL import Image, PngImagePlugin


FRAME_LIMIT = 4
FRAME_SAMPLE_STEP = 4096


def snapshot_pixels(image):
    # MaaFramework's owned, read-only captures can be retained directly.
    if image.flags.owndata and not image.flags.writeable and image.flags.c_contiguous:
        return image
    pixels = image.copy(order='C')
    pixels.setflags(write=False)
    return pixels


def write_frame(path, pixels, note):
    if path.suffix.lower() == '.webp':
        Image.fromarray(pixels[..., ::-1]).save(
            path, format='WEBP', quality=92, method=4, xmp=json.dumps(note, ensure_ascii=False).encode('utf-8'))
    else:
        write_raw_png(path, pixels, note)


def write_raw_png(path, pixels, note):
    metadata = PngImagePlugin.PngInfo()
    metadata.add_itxt('maaplus', json.dumps(note, ensure_ascii=False))
    Image.fromarray(pixels[..., ::-1]).save(path, pnginfo=metadata)


@dataclass(eq=False)
class _Frame:
    pixels: np.ndarray
    digest: str
    last_hit: str = ''
    hit_box: tuple | None = None
    defeat_marker: str = ''
    defeat_box: tuple | None = None


@dataclass
class _TaskFrames:
    recent: OrderedDict = field(default_factory=OrderedDict)
    current: _Frame | None = None
    last_hit: _Frame | None = None
    last_input: _Frame | None = None
    defeat: _Frame | None = None
    source: ReferenceType | None = None

    def remember(self, image):
        if self.source is not None and self.source() is image and image.flags.owndata and not image.flags.writeable:
            return self.current
        return self.capture(image)

    def capture(self, image):
        shape, dtype = image.shape, image.dtype
        current = self.current
        if current is not None and current.pixels.shape == shape and current.pixels.dtype == dtype:
            previous = current.pixels
            # A sparse sample rules out changed screens cheaply. Reuse requires full equality.
            if previous is image or (dtype == np.uint8
                                     and np.array_equal(previous.flat[::FRAME_SAMPLE_STEP], image.flat[::FRAME_SAMPLE_STEP])
                                     and np.array_equal(previous, image)):
                self.source = ref(image)
                return current
        pixels = snapshot_pixels(image)
        digest = sha256(pixels).hexdigest()
        key = (shape, dtype, digest)
        frame = self.recent.pop(key, None)
        if frame is None:
            frame = next((anchor for anchor in (self.last_hit, self.last_input, self.defeat) if anchor is not None
                          and (anchor.pixels.shape, anchor.pixels.dtype, anchor.digest) == key), None)
        if frame is None:
            frame = _Frame(pixels, digest)
        self.recent[key] = frame
        self.source = ref(image)
        self.current = frame
        if len(self.recent) > FRAME_LIMIT:
            self.recent.popitem(last=False)
        return frame


class FailureFrames(Debug):
    """Keep recent images and the important observations until the task finishes."""

    def __init__(self, trace):
        super().__init__(output_dir=trace.assets_dir, save='on_failure', metadata={'run_id': trace.run_id})
        self._trace = trace
        self._tasks = defaultdict(_TaskFrames)
        self._active_task = ''
        self._frames_lock = Lock()

    def observe(self, image, task_name=None):
        with self._frames_lock:
            if task_name is not None:
                self._active_task = task_name
                if task_name:
                    self._tasks.pop('', None)  # Named captures supersede any unassigned startup frame.
            return self._tasks[self._active_task].capture(image).digest

    def _match(self, image, locator, result, label):
        hit = result.hit
        self.record_recognition(image, label, hit, result.box if hit else None)

    def record_recognition(self, image, label, hit, box):
        with self._frames_lock:
            task = self._tasks[self._active_task]
            frame = task.remember(image)
            if hit:
                frame.last_hit = label
                frame.hit_box = tuple(map(int, box)) if box is not None else None
                task.last_hit = frame
            return frame.digest

    def image_digest(self, image):
        with self._frames_lock:
            return self._tasks[self._active_task].remember(image).digest

    def record_input(self, task_name):
        with self._frames_lock:
            if task_name and task_name != self._active_task:
                return None
            task = self._tasks.get(self._active_task)
            if task is not None and task.current is not None:
                task.last_input = task.current
                return task.current.digest
        return None

    def record_defeat(self, image, task_name, marker, box):
        with self._frames_lock:
            task = self._tasks[task_name]
            frame = task.remember(image)
            if frame is task.defeat and marker == frame.defeat_marker:
                return
            frame.defeat_marker = marker
            frame.defeat_box = tuple(map(int, box)) if box is not None else None
            task.defeat = frame
        try:
            self._trace.write('battle.defeat', task=task_name, name=marker, hit=True,
                              box=frame.defeat_box, image_sha256=frame.digest)
        except OSError:
            logging.getLogger(__name__).warning('写入败局识别信息失败', exc_info=True)

    def discard_task(self, task_name):
        with self._frames_lock:
            self._tasks.pop(task_name, None)
            if not self._active_task:
                self._tasks.pop('', None)
            if task_name == self._active_task:
                self._active_task = ''

    @property
    def pending(self):
        with self._frames_lock:
            task = self._tasks.get(self._active_task)
            return len(task.recent) if task else 0

    def flush(self, destination=None):
        with self._frames_lock:
            task_name = getattr(self._trace, 'reporting_task', '') or self._active_task
            task = self._tasks.pop(task_name, None)
            if task is None and not self._active_task and len(self._tasks) == 1:
                task = self._tasks.pop('', None)
        if task is None:
            return []
        latest, last_hit = task.current, task.last_hit
        anchors = tuple(dict.fromkeys(
            frame for frame in (task.defeat, task.last_input, last_hit, latest) if frame is not None))
        recent = list(task.recent.values())
        frames = [*(frame for frame in anchors if frame not in recent), *recent]
        unanchored = [frame for frame in frames if frame not in anchors]
        dropped = set(unanchored[:max(0, len(frames) - FRAME_LIMIT)])
        destination = self.output_dir if destination is None else destination
        destination.mkdir(parents=True, exist_ok=True)
        image_format = getattr(self._trace, 'failure_image_format', 'webp')
        paths = []
        for index, frame in enumerate((frame for frame in frames if frame not in dropped), start=1):
            roles = []
            if frame is task.defeat:
                roles.append('defeat')
            if frame is task.last_input:
                roles.append('last-input')
            if frame is last_hit:
                roles.append('last-hit')
            if frame is latest:
                roles.append('last-frame')
            role = '-'.join(roles) or 'recent'
            path = destination / f'frame-{index}-{role}-{frame.digest}.{image_format}'
            note = {**self.metadata, 'task': task_name, 'image_sha256': frame.digest, 'last_frame': frame is latest,
                    'last_input': frame is task.last_input, 'last_hit': frame.last_hit,
                    'hit_box': frame.hit_box, 'raw': True}
            if frame is task.defeat:
                note.update(defeat_marker=frame.defeat_marker, defeat_box=frame.defeat_box)
            write_frame(path, frame.pixels, note)
            paths.append(path)
        return paths


def create_task_debug(trace, policy):
    if policy == 'off':
        return None
    if policy != 'on_failure':
        return trace.create_debug(max_images=200, save=policy)
    debug = FailureFrames(trace)
    # TraceSession uses this collection to flush Debug writers into the failure bundle.
    trace._debugs.append(debug)
    return debug
