"""Compact task tracing and recognition on the current frame."""
from collections import OrderedDict
from dataclasses import asdict, replace
from hashlib import sha256
from json import dumps
from time import perf_counter

import numpy as np
from maa.controller import Controller
from maa.define import AlgorithmEnum, RecognitionDetail
from maa.pipeline import JAnd, JCustomRecognition, JOCR, JOr, JTemplateMatch
from maaplus import MatchResult, Runtime
from maaplus.locator import locator_name, recognition_type
from .ocr_engine import ocr_slot, uses_ocr
from .recognition import (
    _NORMALIZED_CCOEFF, ColorTemplate, SINGLE_COLOR_SAMPLE_SIZE as SINGLE_COLOR_SAMPLE_SIZE,
    fixed_multi_color_roi, match_fixed_multi_color,
)
from .task_runtime_recognition import (
    _OCR_FIELDS as _OCR_FIELDS,
    _FrameObservation,
    _TemplateGroupMatch as _TemplateGroupMatch,
    _absolute_recognition_detail,
    _changed_bounds,
    _covering_region,
    _fixed_recognition_region,
    _recognition_key,
    _template_group_result,
)


_RECOGNITION_CACHE_LIMIT = 512
_MULTI_COLOR_CACHE_MIN_AREA = 32_768


class LiveRuntime(Runtime):
    __slots__ = ('active_buffs', 'ocr_threads', 'connection_replaced', 'game_package', 'humanizer')

    def swipe(self, points, duration=None, **options):
        humanizer = getattr(self, 'humanizer', None)
        if duration is None and humanizer is not None:
            # Fitts timing needs the path length, which the duration resolver never sees.
            points = tuple(points)
            duration = humanizer.swipe_duration(points)
        return super().swipe(points, duration, **options)

    def match(self, locator, image, *, label=None):
        if uses_ocr(locator):
            with ocr_slot(self):
                return super().match(locator, image, label=label)
        return super().match(locator, image, label=label)

    def close(self):
        from .steps import close_active_buffs
        close_active_buffs(self)
        super().close()

    def screenshot(self):
        # The previous tick has consumed its native results. MaaFramework keeps
        # their history until explicitly cleared, even with debug images disabled.
        if not self.tasker.clear_cache():
            raise RuntimeError('清理 MaaFramework 识别历史缓存失败')
        screenshot = super().screenshot
        started = perf_counter()
        if transport := getattr(self.controller, 'transport', None):
            from .adb import run_transport
            try:
                image = run_transport(screenshot, *transport)
            except RuntimeError:
                fallback = getattr(self.controller, 'software_capture', None)
                if fallback is None:
                    raise
                from .adb import release_controller
                previous = self.controller
                replacement = fallback()
                try:
                    if not self.tasker.bind(self.resource, replacement):
                        raise RuntimeError('无法绑定备用截图控制器')
                except Exception:
                    release_controller(replacement)
                    raise
                self.controller = replacement
                if recognizer := getattr(self, '_recognizer', None):
                    recognizer.controller = replacement
                if notify := getattr(self, 'connection_replaced', None):
                    notify(previous, replacement)
                release_controller(previous)
                image = run_transport(screenshot, *getattr(replacement, 'transport', transport))
        else:
            image = screenshot()
        if profiler := getattr(self.trace, 'profiler', None):
            profiler.event('screenshot', {'elapsed_ms': (perf_counter()-started)*1000})
        return image


class TaskRuntime(LiveRuntime):
    __slots__ = ('_recognizer', '_recognition_matches', '_observed_frame', '_template_checks', '_static_presence')

    def __init__(self, *, tasker, controller, resource, debug, trace, interaction=None):
        super().__init__(tasker=tasker, controller=controller, resource=resource,
                         debug=debug, trace=trace, interaction=interaction)
        # Borrow the bound tasker for recognition. Input and resource ownership stay here.
        self._recognizer = Runtime(tasker=tasker, controller=controller, resource=resource)
        self._recognition_matches = OrderedDict()
        self._observed_frame = None
        self._template_checks = {}
        self._static_presence = None

    def screenshot(self):
        image = super().screenshot()
        if isinstance(self.controller, Controller) and image.flags.owndata:
            # MaaFramework's Python binding has already copied the controller buffer.
            image.setflags(write=False)
        return image

    def _record_recognition(self, image, name, hit, box):
        if self.debug is not None:
            return self.debug.record_recognition(image, name, hit, box)
        return None

    def observe_frame(self, image, task_name):
        fingerprint = (self.debug.observe(image, task_name) if self.debug is not None
                       else sha256(np.ascontiguousarray(image)).hexdigest())
        key = (image.shape, image.dtype, bytes.fromhex(fingerprint))
        previous = self._observed_frame
        # A read-only view can still have a writable owner outside the runtime.
        pixels = image if image.flags.owndata and not image.flags.writeable else image.copy()
        regions = {}
        changed = None
        previous_regions = None
        if previous is not None and previous.key == key:
            regions = previous.regions
        elif (previous is not None and previous.key[:2] == key[:2] and previous.regions
              and image.dtype == np.uint8 and image.ndim == 3 and image.shape[2] == 3):
            changed = _changed_bounds(previous.pixels, pixels)
            previous_regions = previous.regions
            if changed is not None:
                left, top, right, bottom = changed
                regions = {box: digest for box, digest in previous_regions.items()
                           if box[2] <= left or box[0] >= right or box[3] <= top or box[1] >= bottom}
        self._observed_frame = _FrameObservation(image, key, regions, pixels, changed, previous_regions)
        return fingerprint

    def observed_frame_key(self, image):
        """Return the fingerprint already recorded for this exact observation."""
        observed = self._observed_frame
        if observed is not None and observed.image is image:
            return observed.key
        return None

    def _region_digest(self, image, region):
        x, y, width, height, padding = region
        # Include the first-color window, clipped to the actual screenshot.
        bottom = min(y + height + padding, image.shape[0])
        right = min(x + width + padding, image.shape[1])
        observed = self._observed_frame
        if observed is None or observed.image is not image:
            return sha256(np.ascontiguousarray(image[y:bottom, x:right])).digest()
        if x == y == 0 and (bottom, right) == image.shape[:2]:
            observed.regions[(0, 0, right, bottom)] = observed.key[2]
            return observed.key[2]
        digests = observed.regions
        key = (x, y, right, bottom)
        if key not in digests:
            digests[key] = sha256(np.ascontiguousarray(image[y:bottom, x:right])).digest()
        return digests[key]

    def scene_text_possible(self, image, marker):
        """Text must have strokes across rows and columns in the declared OCR region."""
        region = _fixed_recognition_region(marker, image)
        if region is None:
            return True
        x, y, width, height, _ = region
        key = ('text-strokes', region)
        digest = self._region_digest(image, region)
        previous = self._recognition_matches.get(key)
        if previous is not None and previous[0] == digest:
            return previous[1]
        pixels = image[y:y + height, x:x + width]
        possible = bool(np.any(pixels != pixels[0:1]) and np.any(pixels != pixels[:, :1]))
        self._remember_recognition(key, digest, possible)
        return possible

    def _changed_template_region(self, image, marker, region, old_digest):
        """Following a complete miss, only placements covering a changed pixel can newly match."""
        observed = self._observed_frame
        if (observed is None or observed.image is not image or observed.changed is None
                or observed.previous_regions is None or marker.method != _NORMALIZED_CCOEFF
                or marker.green_mask or marker.index != 0 or len(marker.template) != 1):
            return region
        x, y, width, height, _ = region
        right, bottom = x + width, y + height
        if observed.previous_regions.get((x, y, right, bottom)) != old_digest:
            return region
        templates = getattr(self.resource, 'color_templates', None)
        if templates is None:
            return region
        try:
            th, tw = templates.template(marker.template[0]).shape[:2]
        except (KeyError, OSError, TypeError, ValueError):
            return region
        l, t, r, b = observed.changed
        left, top = max(x, l - tw + 1), max(y, t - th + 1)
        last_x, last_y = min(right - tw, r - 1), min(bottom - th, b - 1)
        if left > last_x or top > last_y:
            return region
        return left, top, last_x - left + tw, last_y - top + th, 0

    def template_miss(self, locator, image):
        """Prove that a template is absent from this observation."""
        templates = getattr(self.resource, 'color_templates', None)
        name = locator_name(locator)
        if templates is None or name is None or type(locator) is not JTemplateMatch:
            return False
        region = _fixed_recognition_region(locator, image)
        if region is None:
            return False
        started = perf_counter()
        key = (_recognition_key(locator, image, region), self._region_digest(image, region))
        previous = self._template_checks.get(name)
        if previous is not None and previous[0] == key:
            absent = previous[1]
        else:
            x, y, width, height, _ = region
            absent = templates.rejects_template(locator, image[y:y + height, x:x + width])
            self._template_checks[name] = (key, absent)
        if absent:
            fingerprint = self._record_recognition(image, name, False, None)
            self._trace('recognition', name=name, hit=False, box=None, prefiltered=True, algorithm='TemplateMatch', debug_path=None,
                        image_sha256=fingerprint, elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return absent

    def template_miss_in(self, locator, image, starts):
        """Check for absence in rectangles of possible template top-left positions."""
        templates = getattr(self.resource, 'color_templates', None)
        name = locator_name(locator)
        if (templates is None or name is None or type(locator) is not JTemplateMatch
                or locator.method != _NORMALIZED_CCOEFF or locator.green_mask or locator.index != 0
                or not isinstance(locator.template, (tuple, list)) or len(locator.template) != 1
                or not isinstance(locator.threshold, (tuple, list)) or len(locator.threshold) != 1):
            return False
        score = locator.threshold[0]
        region = _fixed_recognition_region(locator, image)
        if region is None or type(score) not in (int, float) or not .6 <= score <= 1:
            return False
        try:
            template_height, template_width = templates.template(locator.template[0]).shape[:2]
        except (OSError, ValueError):
            return False
        x, y, width, height, _ = region
        if width < template_width or height < template_height:
            return False

        started = perf_counter()
        starts = tuple(starts)
        key = (_recognition_key(locator, image, region), starts, self._region_digest(image, region))
        previous = self._template_checks.get(name)
        if previous is not None and previous[0] == key:
            absent = previous[1]
        else:
            absent = True
            for left, top, span_width, span_height in starts:
                # Include the full template at the last valid origin in each direction.
                right = min(x + width, left + span_width + template_width - 1)
                bottom = min(y + height, top + span_height + template_height - 1)
                left, top = max(x, left), max(y, top)
                w, h = right - left, bottom - top
                if w < template_width or h < template_height:
                    continue
                # Leave room for score rounding when Maa matches a differently sized crop.
                probe = replace(locator, roi=(0, 0, w, h), threshold=[score - .03])
                try:
                    candidate = self._recognizer.match(probe, image[top:bottom, left:right])
                except RuntimeError:
                    return False
                if candidate.detail.algorithm != AlgorithmEnum.TemplateMatch or candidate.hit or candidate.boxes:
                    absent = False
                    break
            self._template_checks[name] = (key, absent)
        if absent:
            fingerprint = self._record_recognition(image, name, False, None)
            self._trace('recognition', name=name, hit=False, box=None, prefiltered=True, algorithm='TemplateMatch', debug_path=None,
                        scope='template_starts', image_sha256=fingerprint,
                        elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return absent

    def _native_detail(self, locator, image, region):
        if region is not None:
            x, y, width, height, padding = region
            templates = getattr(self.resource, 'color_templates', None)
            if (type(locator) is JCustomRecognition and locator.custom_recognition == 'LegacyColorTemplate'
                    and isinstance(templates, ColorTemplate)):
                try:
                    return templates.match_fixed(
                        image, locator, locator_name(locator), (x, y, width, height),
                        lambda marker, crop: self._recognizer.match(marker, crop).detail,
                    )
                except (KeyError, IndexError, OSError, TypeError, ValueError, RuntimeError):
                    # Let the callback handle recognition errors as it does in verbose runs.
                    pass
            right = min(x + width + padding, image.shape[1])
            bottom = min(y + height + padding, image.shape[0])
            # A near-full crop saves little when transferring the frame to Maa.
            if (right - x) * (bottom - y) * 4 < image.shape[0] * image.shape[1] * 3:
                crop = image[y:bottom, x:right]
                if type(locator) is JTemplateMatch:
                    previous = self._template_checks.get(locator_name(locator))
                    # An explicit prefilter and an explicit native match on the same observation are
                    # distinct operations. A previous frame must never disable the next frame's filter.
                    prechecked = previous is not None and previous[0][-1] == self._region_digest(image, region)
                    if templates is not None and not prechecked and templates.rejects_template(locator, crop, fixed_search=True):
                        return RecognitionDetail(
                            reco_id=0, name=locator_name(locator) or '', algorithm=AlgorithmEnum.TemplateMatch,
                            hit=False, box=None, all_results=[], filtered_results=[], best_result=None,
                            raw_detail={'all': [], 'best': None, 'filtered': []},
                            raw_image=np.empty((0, 0, 3), dtype=np.uint8), draw_images=[],
                        )
                marker = replace(locator, roi=(0, 0, width, height))
                detail = self._recognizer.match(marker, crop).detail
                if not detail.raw_image.size and not detail.draw_images:
                    return _absolute_recognition_detail(detail, x, y)
        return self._recognizer.match(locator, image).detail

    def _remember_recognition(self, key, digest, value):
        self._recognition_matches[key] = (digest, value)
        self._recognition_matches.move_to_end(key)
        if len(self._recognition_matches) > _RECOGNITION_CACHE_LIMIT:
            self._recognition_matches.popitem(last=False)

    def static_presence(self, image, keys):
        from .ui import locator
        key = self.observed_frame_key(image)
        previous = self._static_presence
        if previous is not None and previous[0] == keys and (
                previous[1] is image or key is not None and key == previous[2]):
            return previous[3]
        entries = [(pair, locator(*pair)) for pair in keys]
        native = [(pair, marker) for pair, marker in entries if type(marker) is JTemplateMatch]
        matches = set()
        if native:
            results = self.match_template_groups(image, tuple((marker,) for _, marker in native), label='全局守卫')
            if results is NotImplemented:
                return NotImplemented
            matches.update(pair for (pair, _), hit in zip(native, results) if hit.index is not None)
        # Color-checked templates have different semantics from Maa TemplateMatch.
        # Keep their own result, then publish all fixed guard evidence once for this frame.
        matches.update(pair for pair, marker in entries if type(marker) is not JTemplateMatch and self.match(marker, image))
        matches = frozenset(matches)
        self._static_presence = keys, image, key, matches
        return matches

    def first_template_match(self, image, markers, *, label):
        """Match ordered templates in one native job while preserving each search region."""
        regions = tuple(_fixed_recognition_region(marker, image) if type(marker) is JTemplateMatch else None
                        for marker in markers)
        if not regions or None in regions:
            return NotImplemented
        started = perf_counter()
        region = regions[0]
        if any(search != region for search in regions[1:]):
            region = _covering_region(regions)
            _, _, width, height, _ = region
            # Distant regions are cheaper to transfer independently.
            if width * height > sum(width * height for _, _, width, height, _ in regions):
                return NotImplemented
        x, y, width, height, _ = region
        digest = self._region_digest(image, region)
        # Several different friends can show exactly the same reward, even on different pages.
        key = ('first-template', digest, tuple(_recognition_key(marker, image, search)
                                               for marker, search in zip(markers, regions)))
        remembered = self._recognition_matches.pop(key, None)
        if remembered is not None:
            winner, box = remembered[1]
        else:
            batch = JOr(any_of=[
                {'recognition': {'type': 'TemplateMatch', 'param': asdict(replace(
                    marker, roi=(left - x, top - y, search_width, search_height)))}}
                for marker, (left, top, search_width, search_height, _) in zip(markers, regions)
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
        fingerprint = self._record_recognition(image, name, winner is not None, box)
        self._trace('recognition', name=name, hit=winner is not None, box=box, debug_path=None,
                    image_sha256=fingerprint, elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return winner

    def match_template_groups(self, image, groups, *, label):
        """Return the first matching template and its boxes for each independent group."""
        if not groups:
            return NotImplemented
        started = perf_counter()
        entries, pending = [], []
        results = [None] * len(groups)
        for index, markers in enumerate(groups):
            regions = tuple(_fixed_recognition_region(marker, image) if type(marker) is JTemplateMatch else None
                            for marker in markers)
            if not regions or regions[0] is None or any(region != regions[0] for region in regions[1:]):
                return NotImplemented
            region = regions[0]
            digest = self._region_digest(image, region)
            key = ('template-group', tuple(_recognition_key(marker, image, region) for marker in markers))
            entries.append((key, digest))
            # A batch can contain aliases for the same visual field. Reading the
            # first alias must not evict the result used by subsequent aliases.
            remembered = self._recognition_matches.get(key)
            if remembered is not None and remembered[0] == digest:
                results[index] = remembered[1]
            else:
                if remembered is not None and remembered[1].index is None and len(markers) == 1:
                    region = self._changed_template_region(image, markers[0], region, remembered[0])
                pending.append((index, markers, region))

        if pending:
            x, y, width, height, _ = _covering_region([region for _, _, region in pending])
            if len(pending) < 4 and width * height > sum(w * h * len(markers) for _, markers, (_, _, w, h, _) in pending):
                return NotImplemented
            # DirectHit lets And continue to the next group when none of its real templates match.
            sentinel = {'recognition': {'type': 'DirectHit', 'param': {'roi': [0, 0, 1, 1]}}}
            branches = []
            for _, markers, (left, top, w, h, _) in pending:
                roi = left - x, top - y, w, h
                checks = [
                    {'recognition': {'type': 'TemplateMatch', 'param': asdict(replace(marker, roi=roi))}}
                    for marker in markers
                ]
                checks.append(sentinel)
                branches.append({'recognition': {'type': 'Or', 'param': {'any_of': checks}}})
            batch = JAnd(all_of=branches)
            hit = self._recognizer.match(batch, image[y:y + height, x:x + width])
            children = hit.detail.raw_detail
            if (not hit.hit or not isinstance(children, list) or len(children) != len(pending)
                    or hit.detail.raw_image.size or hit.detail.draw_images):
                return NotImplemented
            for (index, markers, _), child in zip(pending, children):
                result = _template_group_result(child, len(markers), x, y)
                if result is None:
                    return NotImplemented
                results[index] = result

        hits = []
        for markers, result, (key, digest) in zip(groups, results, entries):
            self._remember_recognition(key, digest, result)
            if result.index is not None:
                name = locator_name(markers[result.index]) or label
                hits.append({'name': name, 'box': result.box})
                fingerprint = self._record_recognition(image, name, True, result.box)
        if not hits:
            fingerprint = self._record_recognition(image, label, False, None)
        self._trace('recognition', name=label, hit=bool(hits), box=hits[-1]['box'] if hits else None,
                    matches=hits, debug_path=None, image_sha256=fingerprint,
                    elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return tuple(results)

    def cache_ocr_fields(self, image, markers):
        """Recognize nearby required text fields in one Maa job and cache their individual details."""
        get_detail = getattr(self.tasker, 'get_recognition_detail', None)
        if get_detail is None:
            return
        with ocr_slot(self):
            return self._cache_ocr_fields(image, markers)

    def _cache_ocr_fields(self, image, markers):
        pending = []
        for marker in markers:
            if type(marker) is not JOCR or not marker.only_rec or not locator_name(marker):
                return
            region = _fixed_recognition_region(marker, image)
            if region is None:
                return
            key = _recognition_key(marker, image, region)
            digest = self._region_digest(image, region)
            previous = self._recognition_matches.get(key)
            if previous is None or previous[0] != digest:
                pending.append((marker, region, key, digest))
            elif not previous[1].hit:
                return
        if len(pending) < 2:
            return
        x, y, width, height, _ = _covering_region([region for _, region, _, _ in pending])
        if width * height > 2 * sum(w * h for _, (_, _, w, h, _), _, _ in pending):
            return
        batch = JAnd(all_of=[
            {'recognition': {'type': 'OCR', 'param': asdict(replace(marker, roi=(left - x, top - y, w, h)))}}
            for marker, (left, top, w, h, _), _, _ in pending
        ])
        try:
            result = self._recognizer.match(batch, image[y:y + height, x:x + width]).detail
        except RuntimeError:
            return
        children = result.raw_detail
        if (result.algorithm != AlgorithmEnum.And or not isinstance(children, list)
                or not 0 < len(children) <= len(pending) or (result.hit and len(children) != len(pending))
                or result.raw_image.size or result.draw_images):
            return
        # Maa stops at the first missed field. Its individual miss is useful to the normal reader too.
        for (marker, _, key, digest), child in zip(pending, children):
            if (not isinstance(child, dict) or child.get('algorithm') != 'OCR'
                    or type(child.get('reco_id')) is not int):
                return
            detail = self.tasker.get_recognition_detail(child['reco_id'])
            if detail is None or detail.algorithm != AlgorithmEnum.OCR or detail.raw_image.size or detail.draw_images:
                return
            detail = replace(detail, name=locator_name(marker))
            self._remember_recognition(key, digest, _absolute_recognition_detail(detail, x, y))

    def match(self, locator, image, *, label=None):
        if uses_ocr(locator):
            with ocr_slot(self):
                return self._match(locator, image, label=label)
        return self._match(locator, image, label=label)

    def _match(self, locator, image, *, label):
        started = perf_counter()
        name = locator_name(locator)
        color_roi = fixed_multi_color_roi(image, locator, name)
        region = _fixed_recognition_region(locator, image) if name is not None and color_roi is None else None
        key = _recognition_key(locator, image, region) if region is not None else None
        observed = self._observed_frame
        if key is not None:
            digest = self._region_digest(image, region)
        elif (color_roi is not None and observed is not None and observed.image is image
              and (not any(color_roi) or color_roi[2] * color_roi[3] >= _MULTI_COLOR_CACHE_MIN_AREA)):
            # Offsets and masks can read beyond the ROI. The recorded full-frame digest covers them.
            key = name, image.shape, color_roi, dumps(locator.custom_recognition_param)
            digest = observed.key[2]
        detail = None
        if key is not None:
            # Different task labels may refer to identical recognition parameters.
            remembered = self._recognition_matches.pop(key, None)
            if remembered is not None and remembered[0] == digest:
                detail = remembered[1]
        cached = detail is not None
        if detail is None:
            detail = (match_fixed_multi_color(image, locator, name, roi=color_roi) if color_roi is not None
                      else self._native_detail(locator, image, region))
        match = MatchResult(detail, self.click_area)
        if label is None:
            label = name if name is not None else getattr(locator, 'custom_recognition', recognition_type(locator).name)
        hit, box = match.hit, match.box
        fingerprint = self._record_recognition(image, label, hit, box)
        if key is not None and not match.detail.raw_image.size and not match.detail.draw_images:
            self._remember_recognition(key, digest, match.detail)
        self._trace('recognition', name=name, hit=hit, box=box, cached=cached,
                    prefiltered=not cached and type(locator) is JTemplateMatch and not hit and detail.reco_id == 0,
                    algorithm=type(locator).__name__, roi=getattr(locator, 'roi', None),
                    score=getattr(getattr(detail, 'best_result', None), 'score', None), debug_path=match.debug_path, image_sha256=fingerprint,
                    elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return match
