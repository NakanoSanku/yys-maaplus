"""Start model initialization alongside device connection, and gate only OCR jobs."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Condition
from time import perf_counter
from maa.pipeline import JAnd, JOCR, JOr, JRecognition

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .recognition import ocr_warmup_marker
from maa.tasker import Tasker
from maaplus import Runtime
from . import metrics


engine_request = ContextVar('yys_engine_request', default=None)
_loaders = ThreadPoolExecutor(thread_name_prefix='yys-resource')


class _GlobalCapacity:
    """A single FIFO admission queue across all engines, honoring the smallest running limit."""
    def __init__(self):
        self.condition = Condition()
        self.waiting = deque()
        self.active = []

    @contextmanager
    def slot(self, limit):
        request = object()
        collector = metrics.active
        started = perf_counter() if collector is not None else None
        with self.condition:
            self.waiting.append(request)
            try:
                self.condition.wait_for(lambda: self.waiting[0] is request and
                                        len(self.active) < min([limit, *self.active]))
            finally:
                self.waiting.remove(request)
                self.condition.notify_all()
            self.active.append(limit)
        try:
            if collector is not None and started is not None:
                collector.observe('yys_ocr_queue_wait_ms', (perf_counter() - started) * 1000)
            yield
        finally:
            with self.condition:
                self.active.remove(limit)
                self.condition.notify_all()


_capacity = _GlobalCapacity()


def ocr_slot(runtime):
    return _capacity.slot(getattr(runtime, 'ocr_threads', 2))


def uses_ocr(locator):
    if isinstance(locator, JOCR):
        return True
    if isinstance(locator, JAnd):
        return any(uses_ocr(child) for child in locator.all_of)
    if isinstance(locator, JOr):
        return any(uses_ocr(child) for child in locator.any_of)
    if isinstance(locator, JRecognition):
        return locator.type.name == 'OCR' or uses_ocr(locator.param)
    if isinstance(locator, dict):
        if 'recognition' in locator:
            return uses_ocr(locator['recognition'])
        kind = locator.get('type')
        if kind == 'OCR' or getattr(kind, 'name', None) == 'OCR':
            return True
        if 'param' in locator:
            return uses_ocr(locator['param'])
        return any(uses_ocr(child) for key in ('all_of', 'any_of') for child in locator.get(key, ()))
    # A pipeline node reference can resolve to OCR at runtime.
    return isinstance(locator, str)


def load_in_background(loader, settings):
    def load():
        token = engine_request.set(settings)
        try:
            return loader()
        finally:
            engine_request.reset(token)
    return _loaders.submit(load)


def _warm(resource):
    from .diagnostics import ImageController
    controller = ImageController()
    tasker = Tasker()
    if not controller.post_connection().wait().succeeded or not tasker.bind(resource, controller):
        raise RuntimeError('无法绑定 OCR 预热资源')
    image = Image.new('RGB', (160, 48), 'white')
    try:
        font = ImageFont.load_default(size=30)
    except TypeError:  # Pillow before 10.1 only supplies a small bitmap default.
        font = ImageFont.load_default()
        image = Image.new('RGB', (80, 24), 'white')
    ImageDraw.Draw(image).text((4, 2), 'MAA 123', fill='black', font=font)
    if image.size != (160, 48):
        image = image.resize((160, 48), Image.Resampling.NEAREST)
    frame = np.asarray(image)[:, :, ::-1].copy()
    runtime = Runtime(tasker=tasker, controller=controller, resource=resource)
    try:
        for only_rec in (True, False):
            if not runtime.match(ocr_warmup_marker(only_rec), frame):
                raise RuntimeError(f'OCR 预热未读出样本文字 only_rec={only_rec}')
    finally:
        runtime.stop()


def prewarm(resource, settings, cpu_loader):
    """Runs in the resource-loading worker; publish only a fully warmed, usable bundle."""
    with _capacity.slot(settings.ocr_threads):
        try:
            _warm(resource)
        except RuntimeError:
            if settings.inference_ep == 'cpu':
                raise
            resource = cpu_loader()
            _warm(resource)
    return resource
