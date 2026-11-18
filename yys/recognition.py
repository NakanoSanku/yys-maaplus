"""Application-owned callbacks. Never capture another frame or issue input here."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from maa.custom_recognition import CustomRecognition
from maa.define import AlgorithmEnum, CustomRecognitionResult, RecognitionDetail
from maa.pipeline import JCustomRecognition, JRecognitionType, JTemplateMatch


SINGLE_COLOR_SAMPLE_SIZE = 10
_FIRST_MATCH_SCAN_ROWS = 192
_ANCHOR_SCAN_MIN_PIXELS = 16_384
_ANCHOR_SAMPLE_MIN_PIXELS = 32_768
_ANCHOR_SAMPLE_STEP = 24
_ANCHOR_SAMPLE_DENSITY = .04
_PREPARATION_TEMPLATES = frozenset(('准备和挑战/准备.png', '准备和挑战/准备一.png'))
# Smaller search areas are cheaper to check directly with Maa.
_PROJECTION_MIN_AREA = {
    '结算/通用胜利结算.png': 400_000,
    **{name: 200_000 for name in _PREPARATION_TEMPLATES},
}
_PROJECTION_WEIGHTS = 9, 10, 4
_PROJECTION_NORM_SQUARED = sum(weight * weight for weight in _PROJECTION_WEIGHTS)
_NORMALIZED_CCOEFF = 5
_POPUP_TEMPLATES = frozenset((
    '公用/御魂满.png', '游戏弹窗处理/无体力.png', '游戏弹窗处理/断开游戏服务器.png',
    '游戏弹窗处理/战斗断线.png', '游戏弹窗处理/继续战斗.png', '游戏弹窗处理/正在连接.png',
))
_POPUP_MAX_SEARCH_AREA = 65_536


def bgr(color):
    if isinstance(color, str):
        color = int(color.removeprefix('#'), 16)
    return np.array([color & 255, (color >> 8) & 255, (color >> 16) & 255], dtype=np.int16)


@lru_cache(maxsize=512)
def _color_bounds(color, tolerance):
    return tuple((max(0, channel - tolerance), min(255, channel + tolerance))
                 for channel in map(int, bgr(color)))


def _matching_byte_channel(values, low, high):
    if low == high:
        return values == low
    if low == 0:
        return values <= high
    if high == 255:
        return values >= low
    return (values >= low) & (values <= high)


def _matching_pixels(pixels, color, tolerance):
    matching = np.ones(pixels.shape[:-1], dtype=bool)
    byte_channels = pixels.dtype == np.uint8
    for channel, (low, high) in enumerate(_color_bounds(color, tolerance)):
        values = pixels[..., channel]
        if byte_channels:
            if (low, high) != (0, 255):
                matching &= _matching_byte_channel(values, low, high)
        else:
            matching &= (values >= low) & (values <= high)
    return matching


@lru_cache(maxsize=512)
def _ordered_color_bounds(color, tolerance):
    bounds = enumerate(_color_bounds(color, tolerance))
    return tuple(sorted(bounds, key=lambda entry: entry[1][1] - entry[1][0]))


def _anchor_indices(crop, color, tolerance):
    if crop.dtype != np.uint8 or crop.shape[0] * crop.shape[1] < _ANCHOR_SCAN_MIN_PIXELS:
        return np.flatnonzero(_matching_pixels(crop, color, tolerance))
    (channel, limits), *remaining = _ordered_color_bounds(color, tolerance)
    matching = _matching_byte_channel(crop[..., channel], *limits)
    if np.count_nonzero(matching) * 8 <= matching.size:
        # On sparse matches, sample the other channels only at candidate coordinates.
        anchors = np.flatnonzero(matching)
        if anchors.size:
            yy, xx = np.divmod(anchors, crop.shape[1])
            keep = np.ones(anchors.shape, dtype=bool)
            for channel, limits in remaining:
                keep &= _matching_byte_channel(crop[yy, xx, channel], *limits)
            anchors = anchors[keep]
        return anchors
    for channel, limits in remaining:
        matching &= _matching_byte_channel(crop[..., channel], *limits)
    return np.flatnonzero(matching)


def _select_anchor(image, region, first, points, tolerance):
    left, top, right, bottom = region
    original = (0, 0, first)
    if not points or (right - left) * (bottom - top) < _ANCHOR_SAMPLE_MIN_PIXELS:
        return original, points

    def sample(dx, dy, color):
        crop = image[top + dy:bottom + dy:_ANCHOR_SAMPLE_STEP,
                     left + dx:right + dx:_ANCHOR_SAMPLE_STEP]
        return _matching_pixels(crop, color, tolerance)

    initial = sample(*original)
    count = np.count_nonzero(initial)
    if count <= max(1, initial.size * _ANCHOR_SAMPLE_DENSITY):
        return original, points

    # Sampling only chooses the first required match. Every candidate is still checked exactly.
    best_index = None
    seen = {first}
    for index, point in enumerate(points):
        color = point[2]
        if color in seen:
            continue
        seen.add(color)
        matches = np.count_nonzero(sample(*point))
        if matches < count:
            best_index, count = index, matches
        if count == 0:
            break
    if best_index is None:
        return original, points
    return points[best_index], (original, *points[:best_index], *points[best_index + 1:])


def _matching_anchors(image, roi, params, *, first_only=False):
    height, width = image.shape[:2]
    x, y, w, h = roi
    if w == 0 and h == 0:
        x, y, w, h = 0, 0, width, height
    left, top, right, bottom = max(0, x), max(0, y), min(width, x + w), min(height, y + h)
    if left >= right or top >= bottom:
        return None
    tolerance = params['tolerance']
    if not 0 <= tolerance <= 255:
        raise ValueError('color tolerance must be 0..255')
    tolerance = int(tolerance)
    points = params['points']
    # A valid anchor must keep every offset inside the image, even beyond the ROI.
    for dx, dy, _ in points:
        left, top = max(left, -dx), max(top, -dy)
        right, bottom = min(right, width - dx), min(bottom, height - dy)
    if left >= right or top >= bottom:
        return None
    (anchor_x, anchor_y, anchor_color), checks = _select_anchor(
        image, (left, top, right, bottom), params['first'], points, tolerance)
    # A single match only needs the first band containing a valid anchor.
    rows = min(_FIRST_MATCH_SCAN_ROWS, bottom - top) if first_only else bottom - top
    for row in range(top, bottom, rows):
        crop = image[row + anchor_y:min(row + rows, bottom) + anchor_y, left + anchor_x:right + anchor_x]
        anchors = _anchor_indices(crop, anchor_color, tolerance)
        if not anchors.size:
            continue
        # Convert only candidate pixels to coordinates, retaining row-major search order.
        yy, xx = np.divmod(anchors, right - left)
        xx += left
        yy += row
        for dx, dy, color in checks:
            samples = image[yy + dy, xx + dx]
            valid = _matching_pixels(samples, color, tolerance)
            xx, yy = xx[valid], yy[valid]
            if not xx.size:
                break
        if xx.size:
            return xx, yy
    return None


def multi_color(image, roi, params):
    """First anchor in scan order, with samples allowed outside the ROI."""
    candidates = _matching_anchors(image, roi, params, first_only=True)
    if candidates is None:
        return None
    xx, yy = candidates
    x, y = int(xx[0]), int(yy[0])
    height, width = image.shape[:2]
    # Auto.js findMCs returned 25x25 around the anchor.
    return x, y, min(25, width - x), min(25, height - y)


def _masked_color_boxes(image, roi, params, count):
    candidates = _matching_anchors(image, roi, params)
    if candidates is None:
        return []
    points = [(0, 0, params['first']), *params['points']]
    tolerance = int(params['tolerance'])
    # A black mask can create a match if any sampled color accepts black.
    accepts_black = any(all(low == 0 for low, _ in _color_bounds(color, tolerance))
                        for _, _, color in points)
    work = image.copy() if accepts_black else None
    rx, ry, rw, rh = roi
    height, width = image.shape[:2]
    mask_width = max(10, int(params.get('maskWidth', 90)))
    mask_height = max(6, int(params.get('maskHeight', 18)))
    box_width = int(params.get('estimateWidth', 80))
    box_height = int(params.get('estimateHeight', 12))
    found = []
    for _ in range(count):
        if candidates is None or not candidates[0].size:
            break
        xx, yy = candidates
        x, y = int(xx[0]), int(yy[0])
        found.append((x, y, box_width, box_height))
        if len(found) == count:
            break
        left, top = max(rx, x - 4, 0), max(ry, y - 4, 0)
        right = min(width, rx + rw if rw else width, x + mask_width)
        bottom = min(height, ry + rh if rh else height, y + mask_height)
        if work is not None:
            work[top:bottom, left:right] = 0
            candidates = _matching_anchors(work, roi, params)
        else:
            # Invalidate every anchor with any sampled point inside the mask.
            keep = np.ones(xx.shape, dtype=bool)
            for dx, dy, _ in points:
                keep &= (xx < left - dx) | (xx >= right - dx) | (yy < top - dy) | (yy >= bottom - dy)
            candidates = xx[keep], yy[keep]
    return found


def _multi_color_results(image, roi, params):
    count = max(1, int(params.get('macMax', params.get('max', 1))))
    if count == 1:
        box = multi_color(image, roi, params)
        boxes = () if box is None else (box,)
    else:
        boxes = _masked_color_boxes(image, roi, params, count)
    return count, [{'box': box, 'detail': {'algorithm': 'legacy_multi_color', 'anchor': list(box[:2])}}
                   for box in boxes]


class MultiColor(CustomRecognition):
    def analyze(self, context, argv):
        count, results = _multi_color_results(argv.image, argv.roi, json.loads(argv.custom_recognition_param))
        if not results:
            return None
        if count == 1:
            return self.AnalyzeResult(box=results[0]['box'], detail=results[0]['detail'])
        return self.AnalyzeResult(box=results[0]['box'], detail={'$all': results, '$filtered': results})


def fixed_multi_color_roi(image, locator, name):
    """Find the ROI for a multi-color marker that can run on the BGR frame."""
    if (not name or type(locator) is not JCustomRecognition or locator.custom_recognition != 'LegacyMultiColor'
            or locator.index != 0 or locator.roi_offset not in ((0, 0, 0, 0), [0, 0, 0, 0])
            or not isinstance(locator.custom_recognition_param, dict)):
        return None
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        return None
    roi = locator.roi
    if not isinstance(roi, (tuple, list)) or len(roi) != 4 or any(type(value) is not int for value in roi):
        return None
    x, y, width, height = roi
    if any(roi) and (x < 0 or y < 0 or width <= 0 or height <= 0
                     or x + width > image.shape[1] or y + height > image.shape[0]):
        return None
    return tuple(roi)


def match_fixed_multi_color(image, locator, name, *, roi=None):
    """Run the project's fixed-ROI callback on the original BGR frame."""
    if roi is None:
        roi = fixed_multi_color_roi(image, locator, name)
        if roi is None:
            return None
    _, results = _multi_color_results(image, roi, locator.custom_recognition_param)
    filtered = [{**item, 'box': list(item['box'])} for item in results]
    all_results = filtered or [{'box': [0, 0, 0, 0], 'detail': ''}]
    best = filtered[0] if filtered else None
    return RecognitionDetail(
        reco_id=0, name=name, algorithm=AlgorithmEnum.Custom, hit=bool(results),
        box=results[0]['box'] if results else None,
        all_results=[CustomRecognitionResult(**item) for item in all_results],
        filtered_results=[CustomRecognitionResult(**item) for item in filtered],
        best_result=CustomRecognitionResult(**best) if best else None,
        raw_detail={'all': all_results, 'best': best, 'filtered': filtered},
        raw_image=np.empty((0, 0, 3), dtype=np.uint8), draw_images=[],
    )


@lru_cache(maxsize=256)
def _sample_offsets(width, height, samples):
    size = math.ceil(math.sqrt(samples))
    points = [(math.floor((c + 1) * (width - 1) / (size + 1) + .5),
               math.floor((r + 1) * (height - 1) / (size + 1) + .5))
              for r in range(size) for c in range(size)][:samples]
    return np.asarray(points, dtype=np.intp).T


def color_check(image, template, box, tolerance=30, samples=1, ratio=.7):
    """Port game.js isTemplateColorMatch, including its unusual 10x10 first-color search."""
    x, y, _, _ = box
    height, width = template.shape[:2]
    if x < 0 or y < 0 or x + width > image.shape[1] or y + height > image.shape[0]:
        return False
    if samples <= 1:
        patch = image[y:y + SINGLE_COLOR_SAMPLE_SIZE, x:x + SINGLE_COLOR_SAMPLE_SIZE, :3].astype(np.int16)
        return bool(np.any(np.max(np.abs(patch - template[0, 0, :3]), axis=2) <= tolerance))
    dx, dy = _sample_offsets(width, height, samples)
    actual = image[y + dy, x + dx, :3].astype(np.int16)
    expected = template[dy, dx, :3]
    matches = np.count_nonzero(np.all(np.abs(actual - expected) <= tolerance, axis=1))
    return matches / samples >= max(.1, min(ratio, 1))


def _project_bgr(image):
    blue, green, red = _PROJECTION_WEIGHTS
    plane = np.multiply(image[..., 0], blue, dtype=np.uint16, casting='unsafe')
    plane += np.multiply(image[..., 1], green, dtype=np.uint16, casting='unsafe')
    plane += np.multiply(image[..., 2], red, dtype=np.uint16, casting='unsafe')
    return plane


def _integral_image(image):
    integral = np.empty((image.shape[0] + 1, image.shape[1] + 1), dtype=np.int64)
    integral[0, :] = 0
    integral[:, 0] = 0
    # Accumulate both directions over contiguous rows to avoid a strided column pass.
    for y, row in enumerate(image, 1):
        totals = integral[y, 1:]
        np.cumsum(row, dtype=np.int64, out=totals)
        totals += integral[y - 1, 1:]
    return integral


def _window_sums(integral, height, width):
    sums = integral[height:, width:] - integral[:-height, width:]
    sums -= integral[height:, :-width]
    sums += integral[:-height, :-width]
    return sums


@dataclass(frozen=True)
class _ProjectedFrame:
    spectrum: np.ndarray
    pixel_sums: np.ndarray
    squared_sums: np.ndarray


def _project_frame(image, fft_shape):
    pixels = _project_bgr(image)
    return _ProjectedFrame(
        np.fft.rfft2(pixels, s=fft_shape, axes=(0, 1)),
        _integral_image(pixels),
        _integral_image(np.square(pixels, dtype=np.int32)),
    )


def _fft_length(length):
    # Prefer small radices without padding the transform to a fixed grid.
    power_of_two = 1 << (length - 1).bit_length()
    for size in range(length, power_of_two):
        rest = size
        for factor in (2, 3, 5):
            while rest % factor == 0:
                rest //= factor
        if rest == 1:
            return size
    return power_of_two


@dataclass(frozen=True)
class _ProjectedTemplate:
    spectrum: np.ndarray
    fft_shape: tuple[int, int]
    height: int
    width: int
    energy: int
    energy_fraction: float

    def could_match(self, image, threshold, project_frame):
        # For a match with multichannel correlation t, its projected correlation
        # c must satisfy t² <= p*c² + (1-p), where p is the template energy
        # fraction along the projection. The orthogonal remainder contributes
        # at most its norm by Cauchy-Schwarz. A nonpositive c contributes zero.
        # Leave a score margin for Maa's single-precision template matcher.
        conservative_threshold = threshold - .03
        if conservative_threshold <= 0:
            return True
        minimum_squared = 1 - (1 - conservative_threshold ** 2) / self.energy_fraction
        if minimum_squared <= 0:
            return True

        frame = project_frame(image, self.fft_shape)
        height, width = self.height, self.width
        count = height * width
        rows, columns = image.shape[0] - height + 1, image.shape[1] - width + 1
        # The horizontal inverse transform only needs rows with a complete template window.
        vertical = np.fft.ifft(frame.spectrum * self.spectrum, axis=0)
        covariance = np.fft.irfft(vertical[:rows], n=self.fft_shape[1], axis=1)[:, :columns]
        covariance += count  # Allow transform round-off in the scaled covariance.
        np.maximum(covariance, 0, out=covariance)
        np.square(covariance, out=covariance)
        sums = _window_sums(frame.pixel_sums, height, width)
        energy = _window_sums(frame.squared_sums, height, width)
        energy *= count
        energy -= np.square(sums, out=sums)
        return bool(np.any((energy > 0) & (covariance >= energy * (self.energy * minimum_squared))))


class ColorTemplate(CustomRecognition):
    def __init__(self, image_dir: Path):
        super().__init__()
        self.image_dir = image_dir.resolve()
        self._preparation_projection = None

    @lru_cache(maxsize=128)
    def template(self, name):
        path = (self.image_dir / name).resolve()
        if self.image_dir not in path.parents:
            raise ValueError('template outside image directory')
        with Image.open(path) as im:
            return np.asarray(im.convert('RGB'))[:, :, ::-1].astype(np.int16)

    @lru_cache(maxsize=8)
    def _template_projection(self, name, image_shape):
        return self._build_projection(name, image_shape)

    @lru_cache(maxsize=24)
    def _popup_projection(self, name, image_shape):
        # Small, frequent popup checks must not evict the battle projections.
        return self._build_projection(name, image_shape)

    def _build_projection(self, name, image_shape):
        try:
            template = self.template(name)
        except (OSError, ValueError):
            return None
        height, width = template.shape[:2]
        count = height * width
        rows, columns = image_shape
        # Bound the integer energy calculations and require a complete template window.
        if count > 16_384 or height > rows or width > columns:
            return None
        channels = template.reshape(-1, 3).astype(np.int64)
        energy = int((count * np.square(channels).sum(axis=0) - np.square(channels.sum(axis=0))).sum())
        plane = _project_bgr(template)
        pixel_sum = int(plane.sum())
        projected_energy = count * int(np.square(plane, dtype=np.int64).sum()) - pixel_sum ** 2
        if energy <= 0 or projected_energy <= 0:
            return None
        shape = (_fft_length(rows), _fft_length(columns))
        # Center and scale the template once so the inverse transform directly
        # gives count * sum(image * template) - sum(image) * sum(template).
        centered = count * plane.astype(np.int64) - pixel_sum
        spectrum = np.fft.rfft2(centered, s=shape, axes=(0, 1)).conj()
        return _ProjectedTemplate(spectrum, shape, height, width, projected_energy,
                                  projected_energy / (_PROJECTION_NORM_SQUARED * energy))

    def _project_preparation_frame(self, image, fft_shape):
        # Both preparation variants read this exact crop in separate Maa callbacks.
        # Compare an immutable crop because Maa can reuse the original buffer.
        key = image.shape, fft_shape, image.tobytes()
        cached = self._preparation_projection
        if cached and cached[0] == key:
            return cached[1]
        frame = _project_frame(image, fft_shape)
        self._preparation_projection = (key, frame)
        return frame

    def rejects_popup(self, locator, crop):
        """Reject only configurations for which the correlation bound applies."""
        if (type(locator) is not JTemplateMatch or locator.method != _NORMALIZED_CCOEFF
                or locator.green_mask or locator.index != 0
                or not isinstance(locator.template, (list, tuple)) or len(locator.template) != 1
                or locator.template[0] not in _POPUP_TEMPLATES
                or not isinstance(locator.threshold, (list, tuple)) or len(locator.threshold) != 1):
            return False
        score = locator.threshold[0]
        height, width = crop.shape[:2]
        if type(score) not in (int, float) or not .8 <= score <= 1 or height * width > _POPUP_MAX_SEARCH_AREA:
            return False
        projection = self._popup_projection(locator.template[0], (height, width))
        return projection is not None and not projection.could_match(crop, score, _project_frame)

    def analyze(self, context, argv):
        params = json.loads(argv.custom_recognition_param)
        image = argv.image
        roi = tuple(argv.roi)
        x, y, width, height = roi
        if (x >= 0 and y >= 0 and width > 0 and height > 0
                and x + width <= image.shape[1] and y + height <= image.shape[0]):
            # The nested matcher only reads this ROI. Transfer that crop once,
            # then use the original frame for color checks at absolute coordinates.
            source = np.ascontiguousarray(image[y:y + height, x:x + width])
            roi = (0, 0, width, height)
        else:
            source = image
            x = y = 0
        for index, name in enumerate(params['templates']):
            threshold = params['thresholds'][min(index, len(params['thresholds']) - 1)]
            minimum_area = _PROJECTION_MIN_AREA.get(name)
            if (minimum_area is not None and type(threshold) in (int, float) and 0 < threshold <= 1
                    and source.dtype == np.uint8 and source.ndim == 3 and source.shape[2] == 3):
                rows, columns = source.shape[:2]
                if (roi == (0, 0, columns, rows) and rows * columns >= minimum_area
                        and rows <= 720 and columns <= 1280):
                    projection = self._template_projection(name, (rows, columns))
                    projector = self._project_preparation_frame if name in _PREPARATION_TEMPLATES else _project_frame
                    if projection is not None and not projection.could_match(source, threshold, projector):
                        continue
            detail = context.run_recognition_direct(
                JRecognitionType.TemplateMatch,
                JTemplateMatch(template=[name], roi=roi, threshold=[threshold], method=_NORMALIZED_CCOEFF), source)
            if detail is None or not detail.hit or detail.box is None:
                continue
            left, top, w, h = detail.box
            box = (left + x, top + y, w, h)
            if color_check(image, self.template(name), box, params['tolerance'], params['samples'], params['ratio']):
                return self.AnalyzeResult(box=box, detail={'algorithm': 'legacy_color_template', 'template': name})
        return None


def register(resource, image_dir):
    templates = ColorTemplate(image_dir)
    for name, callback in {'LegacyMultiColor': MultiColor(), 'LegacyColorTemplate': templates}.items():
        if not resource.register_custom_recognition(name, callback):
            raise RuntimeError(f'注册识别失败: {name}')
    return templates
