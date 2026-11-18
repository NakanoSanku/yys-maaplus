"""Compact task tracing and recognition on the current frame."""
from collections import OrderedDict
from time import perf_counter

import numpy as np
from maa.pipeline import JTemplateMatch
from maaplus import MatchResult, Runtime
from maaplus.locator import locator_name
from .recognition import match_fixed_multi_color


_TEMPLATE_CACHE_LIMIT = 32
_TEMPLATE_REGION_BYTES = 128 * 1024


def _template_snapshot(locator, image):
    if (type(locator) is not JTemplateMatch or locator.roi_offset != (0, 0, 0, 0)
            or locator.order_by not in ('Horizontal', 'Vertical', 'Score', 'Area')):
        return None
    roi = locator.roi
    if not isinstance(roi, (list, tuple)) or len(roi) != 4 or any(type(v) is not int for v in roi):
        return None
    x, y, width, height = roi
    if (image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8
            or x < 0 or y < 0 or width <= 0 or height <= 0
            or x + width > image.shape[1] or y + height > image.shape[0]
            or width * height * 3 > _TEMPLATE_REGION_BYTES):
        return None
    # Compare the complete search region. Other screen changes, such as animated
    # avatars, cannot affect a template that searches only these pixels.
    templates = tuple(locator.template) if isinstance(locator.template, list) else locator.template
    thresholds = tuple(locator.threshold) if isinstance(locator.threshold, list) else locator.threshold
    return (image.shape, (x, y, width, height), templates, thresholds,
            locator.order_by, locator.index, locator.method, locator.green_mask,
            image[y:y + height, x:x + width].tobytes())


class TaskRuntime(Runtime):
    __slots__ = ('_recognizer', '_template_matches')

    def __init__(self, *, tasker, controller, resource, debug, trace, interaction=None):
        super().__init__(tasker=tasker, controller=controller, resource=resource,
                         debug=debug, trace=trace, interaction=interaction)
        # Borrow the bound tasker for recognition. Input and resource ownership stay here.
        self._recognizer = Runtime(tasker=tasker, controller=controller, resource=resource, debug=debug)
        self._template_matches = OrderedDict()

    def match(self, locator, image, *, label=None):
        started = perf_counter()
        name = locator_name(locator)
        detail = match_fixed_multi_color(image, locator, name)
        snapshot = _template_snapshot(locator, image) if name is not None and detail is None else None
        if snapshot is not None:
            remembered = self._template_matches.pop(id(locator), None)
            if remembered is not None and remembered[0] == snapshot:
                detail = remembered[1]
        if detail is None:
            result = self._recognizer.match(locator, image, label=label)
            match = MatchResult(result.detail, self.click_area, result.debug_path)
        else:
            match = MatchResult(detail, self.click_area)
            match.debug_path = self.debug._match(image, locator, match, name if label is None else label)
        if snapshot is not None and not match.detail.raw_image.size and not match.detail.draw_images:
            self._template_matches[id(locator)] = (snapshot, match.detail)
            if len(self._template_matches) > _TEMPLATE_CACHE_LIMIT:
                self._template_matches.popitem(last=False)
        self._trace('recognition', name=name, hit=match.hit, box=match.box,
                    debug_path=match.debug_path, image_sha256=self.debug.image_digest(image),
                    elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return match
