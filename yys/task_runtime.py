"""Compact task tracing and recognition on the current frame."""
from collections import OrderedDict
from dataclasses import asdict, fields, replace
from hashlib import sha256
from json import dumps
from time import perf_counter

import numpy as np
from maa.define import Rect
from maa.pipeline import JCustomRecognition, JOCR, JOr, JTemplateMatch
from maaplus import MatchResult, Runtime
from maaplus.locator import locator_name, recognition_type
from .recognition import SINGLE_COLOR_SAMPLE_SIZE, fixed_multi_color_roi, match_fixed_multi_color


_RECOGNITION_CACHE_LIMIT = 128
_MULTI_COLOR_CACHE_MIN_AREA = 32_768
_OCR_FIELDS = tuple(field.name for field in fields(JOCR))


def _fixed_recognition_region(locator, image):
    if type(locator) in (JTemplateMatch, JOCR):
        if locator.order_by not in ('Horizontal', 'Vertical', 'Score', 'Area'):
            return None
        padding = 0
    elif type(locator) is JCustomRecognition and locator.custom_recognition == 'LegacyColorTemplate':
        params = locator.custom_recognition_param
        if locator.index != 0 or not isinstance(params, dict) or type(params.get('samples')) is not int:
            return None
        # The callback may verify the first color beyond the template's search area.
        padding = SINGLE_COLOR_SAMPLE_SIZE - 1 if params['samples'] <= 1 else 0
    else:
        return None
    if locator.roi_offset not in ((0, 0, 0, 0), [0, 0, 0, 0]):
        return None
    roi = locator.roi
    if not isinstance(roi, (list, tuple)) or len(roi) != 4 or any(type(v) is not int for v in roi):
        return None
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
        return None
    x, y, width, height = roi
    if not any(roi):
        height, width = image.shape[:2]
    if (x < 0 or y < 0 or width <= 0 or height <= 0
            or x + width > image.shape[1] or y + height > image.shape[0]):
        return None
    return x, y, width, height, padding


def _recognition_key(locator, image, region):
    if type(locator) is JTemplateMatch:
        templates = tuple(locator.template) if isinstance(locator.template, list) else locator.template
        thresholds = tuple(locator.threshold) if isinstance(locator.threshold, list) else locator.threshold
        config = templates, thresholds, locator.order_by, locator.index, locator.method, locator.green_mask
    elif type(locator) is JOCR:
        # The text filters, replacements, and model are part of the observation.
        # Encode the live field values directly without first deep-copying their lists.
        try:
            config = dumps(tuple(getattr(locator, name) for name in _OCR_FIELDS))
        except TypeError:
            config = dumps(asdict(locator))
    elif type(locator) is JCustomRecognition and locator.custom_recognition == 'LegacyColorTemplate':
        config = locator.custom_recognition, dumps(locator.custom_recognition_param)
    else:
        return None
    return type(locator), image.shape, region, config


def _absolute_recognition_detail(detail, x, y):
    if x == 0 and y == 0:
        return detail

    def absolute_box(box):
        if box is None:
            return None
        left, top, width, height = box
        # Maa can also report an empty placeholder when it has no candidate.
        if not width or not height:
            return box
        absolute = (left + x, top + y, width, height)
        if isinstance(box, Rect):
            return Rect(*absolute)
        return list(absolute) if isinstance(box, list) else absolute

    def absolute_result(result):
        return replace(result, box=absolute_box(result.box))

    def absolute_entry(entry):
        return {**entry, 'box': absolute_box(entry['box'])}

    raw = detail.raw_detail.copy()
    for key in ('all', 'filtered'):
        if key in raw:
            raw[key] = [absolute_entry(entry) for entry in raw[key]]
    if raw.get('best') is not None:
        raw['best'] = absolute_entry(raw['best'])
    return replace(
        detail, box=absolute_box(detail.box), raw_detail=raw,
        all_results=[absolute_result(result) for result in detail.all_results],
        filtered_results=[absolute_result(result) for result in detail.filtered_results],
        best_result=absolute_result(detail.best_result) if detail.best_result is not None else None,
    )


class TaskRuntime(Runtime):
    __slots__ = ('_recognizer', '_recognition_matches', '_observed_frame', '_popup_checks')

    def __init__(self, *, tasker, controller, resource, debug, trace, interaction=None):
        super().__init__(tasker=tasker, controller=controller, resource=resource,
                         debug=debug, trace=trace, interaction=interaction)
        # Borrow the bound tasker for recognition. Input and resource ownership stay here.
        self._recognizer = Runtime(tasker=tasker, controller=controller, resource=resource)
        self._recognition_matches = OrderedDict()
        self._observed_frame = None
        self._popup_checks = {}

    def observe_frame(self, image, task_name):
        fingerprint = self.debug.observe(image, task_name)
        previous = self._observed_frame
        # A controller that republishes the same buffer still starts a fresh observation.
        digest = (sha256(np.ascontiguousarray(image)).digest() if previous is not None and previous[0] is image
                  else bytes.fromhex(fingerprint))
        self._observed_frame = (image, digest, {})

    def observed_frame_key(self, image):
        """Return the fingerprint already recorded for this exact observation."""
        observed = self._observed_frame
        if observed is not None and observed[0] is image:
            return image.shape, image.dtype, observed[1]
        return None

    def _region_digest(self, image, region):
        x, y, width, height, padding = region
        # Include the first-color window, clipped to the actual screenshot.
        bottom = min(y + height + padding, image.shape[0])
        right = min(x + width + padding, image.shape[1])
        observed = self._observed_frame
        if observed is None or observed[0] is not image:
            return sha256(np.ascontiguousarray(image[y:bottom, x:right])).digest()
        if x == y == 0 and (bottom, right) == image.shape[:2]:
            return observed[1]
        digests = observed[2]
        key = (x, y, right, bottom)
        if key not in digests:
            digests[key] = sha256(np.ascontiguousarray(image[y:bottom, x:right])).digest()
        return digests[key]

    def popup_miss(self, locator, image):
        """Prove a shared popup is absent without a native match for this check."""
        templates = getattr(self.resource, 'color_templates', None)
        name = locator_name(locator)
        if templates is None or name is None or type(locator) is not JTemplateMatch:
            return False
        region = _fixed_recognition_region(locator, image)
        if region is None:
            return False
        started = perf_counter()
        key = (_recognition_key(locator, image, region), self._region_digest(image, region))
        previous = self._popup_checks.get(name)
        if previous is not None and previous[0] == key:
            absent = previous[1]
        else:
            x, y, width, height, _ = region
            absent = templates.rejects_popup(locator, image[y:y + height, x:x + width])
            self._popup_checks[name] = (key, absent)
        if absent:
            fingerprint = self.debug.record_recognition(image, name, False, None)
            self._trace('recognition', name=name, hit=False, box=None, debug_path=None,
                        image_sha256=fingerprint, elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return absent

    def _native_detail(self, locator, image, region):
        if region is not None:
            x, y, width, height, padding = region
            right = min(x + width + padding, image.shape[1])
            bottom = min(y + height + padding, image.shape[0])
            # A near-full crop saves little when transferring the frame to Maa.
            if (right - x) * (bottom - y) * 4 < image.shape[0] * image.shape[1] * 3:
                crop = image[y:bottom, x:right]
                marker = replace(locator, roi=(0, 0, width, height))
                detail = self._recognizer.match(marker, crop).detail
                if not detail.raw_image.size and not detail.draw_images:
                    return _absolute_recognition_detail(detail, x, y)
        return self._recognizer.match(locator, image).detail

    def _remember_recognition(self, key, digest, value):
        self._recognition_matches[key] = (digest, value)
        if len(self._recognition_matches) > _RECOGNITION_CACHE_LIMIT:
            self._recognition_matches.popitem(last=False)

    def first_template_match(self, image, markers, *, label):
        """Match an ordered set of templates sharing one fixed crop in a single native job."""
        region = _fixed_recognition_region(markers[0], image) if markers else None
        if region is None or any(type(marker) is not JTemplateMatch
                                 or _fixed_recognition_region(marker, image) != region for marker in markers):
            return NotImplemented
        started = perf_counter()
        x, y, width, height, _ = region
        digest = self._region_digest(image, region)
        # Several different friends can show exactly the same reward, even on different pages.
        key = ('first-template', digest, tuple(_recognition_key(marker, image, region) for marker in markers))
        remembered = self._recognition_matches.pop(key, None)
        if remembered is not None:
            winner, box = remembered[1]
        else:
            local_roi = (0, 0, width, height)
            batch = JOr(any_of=[
                {'recognition': {'type': 'TemplateMatch', 'param': asdict(replace(marker, roi=local_roi))}}
                for marker in markers
            ])
            hit = self._recognizer.match(batch, image[y:y + height, x:x + width])
            children = hit.detail.raw_detail
            if (not isinstance(children, list) or len(children) > len(markers)
                    or any(child.get('algorithm') != 'TemplateMatch' for child in children)):
                return NotImplemented
            winner = next((index for index, child in enumerate(children) if child.get('box')), None)
            if hit.hit != (winner is not None) or (winner is None and len(children) != len(markers)):
                return NotImplemented
            box = None
            if winner is not None:
                left, top, matched_width, matched_height = children[winner]['box']
                if tuple(hit.box or ()) != (left, top, matched_width, matched_height):
                    return NotImplemented
                box = (left + x, top + y, matched_width, matched_height)
        self._remember_recognition(key, digest, (winner, box))
        name = (locator_name(markers[winner]) or label) if winner is not None else label
        fingerprint = self.debug.record_recognition(image, name, winner is not None, box)
        self._trace('recognition', name=name, hit=winner is not None, box=box, debug_path=None,
                    image_sha256=fingerprint, elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return winner

    def match(self, locator, image, *, label=None):
        started = perf_counter()
        name = locator_name(locator)
        color_roi = fixed_multi_color_roi(image, locator, name)
        region = _fixed_recognition_region(locator, image) if name is not None and color_roi is None else None
        key = _recognition_key(locator, image, region) if region is not None else None
        observed = self._observed_frame
        if key is not None:
            digest = self._region_digest(image, region)
        elif (color_roi is not None and observed is not None and observed[0] is image
              and (not any(color_roi) or color_roi[2] * color_roi[3] >= _MULTI_COLOR_CACHE_MIN_AREA)):
            # Offsets and masks can read beyond the ROI. The recorded full-frame digest covers them.
            key = name, image.shape, color_roi, dumps(locator.custom_recognition_param)
            digest = observed[1]
        detail = None
        if key is not None:
            # Different task labels may refer to identical recognition parameters.
            remembered = self._recognition_matches.pop(key, None)
            if remembered is not None and remembered[0] == digest:
                detail = remembered[1]
        if detail is None:
            detail = (match_fixed_multi_color(image, locator, name, roi=color_roi) if color_roi is not None
                      else self._native_detail(locator, image, region))
        match = MatchResult(detail, self.click_area)
        if label is None:
            label = name if name is not None else getattr(locator, 'custom_recognition', recognition_type(locator).name)
        hit, box = match.hit, match.box
        fingerprint = self.debug.record_recognition(image, label, hit, box)
        if key is not None and not match.detail.raw_image.size and not match.detail.draw_images:
            self._remember_recognition(key, digest, match.detail)
        self._trace('recognition', name=name, hit=hit, box=box,
                    debug_path=match.debug_path, image_sha256=fingerprint,
                    elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return match
