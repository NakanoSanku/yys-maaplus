"""Application-owned callbacks. Never capture another frame or issue input here."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from maa.custom_recognition import CustomRecognition
from maa.define import AlgorithmEnum, CustomRecognitionResult, RecognitionDetail
from maa.pipeline import JCustomRecognition, JRecognitionType, JTemplateMatch


SINGLE_COLOR_SAMPLE_SIZE = 10


def bgr(color):
    if isinstance(color, str):
        color = int(color.removeprefix('#'), 16)
    return np.array([color & 255, (color >> 8) & 255, (color >> 16) & 255], dtype=np.int16)


@lru_cache(maxsize=512)
def _color_bounds(color, tolerance):
    return tuple((max(0, channel - tolerance), min(255, channel + tolerance))
                 for channel in map(int, bgr(color)))


def _matching_pixels(pixels, color, tolerance):
    matching = np.ones(pixels.shape[:-1], dtype=bool)
    byte_channels = pixels.dtype == np.uint8
    for channel, (low, high) in enumerate(_color_bounds(color, tolerance)):
        values = pixels[..., channel]
        if byte_channels and low == high:
            matching &= values == low
        else:
            # Byte values already satisfy the clipped ends of the range.
            if not byte_channels or low > 0:
                matching &= values >= low
            if not byte_channels or high < 255:
                matching &= values <= high
    return matching


def multi_color(image, roi, params):
    """First anchor, scan order; offsets may lie outside ROI but never outside image."""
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
    crop = image[top:bottom, left:right]
    anchors = np.flatnonzero(_matching_pixels(crop, params['first'], tolerance))
    if not anchors.size:
        return None
    # Convert only candidate pixels to coordinates, retaining row-major search order.
    yy, xx = np.divmod(anchors, right - left)
    xx += left
    yy += top
    for dx, dy, color in points:
        samples = image[yy + dy, xx + dx]
        valid = _matching_pixels(samples, color, tolerance)
        xx, yy = xx[valid], yy[valid]
        if not xx.size:
            return None
    # Auto.js findMCs returned 25x25 around the anchor, not the sampled envelope.
    x, y = int(xx[0]), int(yy[0])
    return x, y, min(25, width - x), min(25, height - y)


def _multi_color_results(image, roi, params):
    count = max(1, int(params.get('macMax', params.get('max', 1))))
    work = image.copy() if count > 1 else image
    results = []
    for _ in range(count):
        box = multi_color(work, roi, params)
        if box is None:
            break
        x, y = box[:2]
        if count > 1:
            box = (x, y, int(params.get('estimateWidth', 80)), int(params.get('estimateHeight', 12)))
        results.append({'box': box, 'detail': {'algorithm': 'legacy_multi_color', 'anchor': [x, y]}})
        if count > 1:
            rx, ry, rw, rh = roi
            right = min(work.shape[1], rx + rw if rw else work.shape[1], x + max(10, int(params.get('maskWidth', 90))))
            bottom = min(work.shape[0], ry + rh if rh else work.shape[0], y + max(6, int(params.get('maskHeight', 18))))
            work[max(ry, y-4, 0):bottom, max(rx, x-4, 0):right] = 0
    return count, results


class MultiColor(CustomRecognition):
    def analyze(self, context, argv):
        count, results = _multi_color_results(argv.image, argv.roi, json.loads(argv.custom_recognition_param))
        if not results:
            return None
        if count == 1:
            return self.AnalyzeResult(box=results[0]['box'], detail=results[0]['detail'])
        return self.AnalyzeResult(box=results[0]['box'], detail={'$all': results, '$filtered': results})


def match_fixed_multi_color(image, locator, name):
    """Run the project's fixed-ROI callback on the original BGR frame."""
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


def color_check(image, template, box, tolerance=30, samples=1, ratio=.7):
    """Port game.js isTemplateColorMatch, including its unusual 10x10 first-color search."""
    x, y, _, _ = box
    height, width = template.shape[:2]
    if x < 0 or y < 0 or x + width > image.shape[1] or y + height > image.shape[0]:
        return False
    if samples <= 1:
        patch = image[y:y + SINGLE_COLOR_SAMPLE_SIZE, x:x + SINGLE_COLOR_SAMPLE_SIZE, :3].astype(np.int16)
        return bool(np.any(np.max(np.abs(patch - template[0, 0, :3]), axis=2) <= tolerance))
    size = math.ceil(math.sqrt(samples))
    offsets = [(math.floor((c + 1) * (width - 1) / (size + 1) + .5),
                math.floor((r + 1) * (height - 1) / (size + 1) + .5))
               for r in range(size) for c in range(size)][:samples]
    matches = sum(bool(np.all(np.abs(image[y + dy, x + dx, :3].astype(np.int16) - template[dy, dx, :3]) <= tolerance))
                  for dx, dy in offsets)
    return matches / samples >= max(.1, min(ratio, 1))


class ColorTemplate(CustomRecognition):
    def __init__(self, image_dir: Path):
        super().__init__()
        self.image_dir = image_dir.resolve()

    @lru_cache(maxsize=128)
    def template(self, name):
        path = (self.image_dir / name).resolve()
        if self.image_dir not in path.parents:
            raise ValueError('template outside image directory')
        with Image.open(path) as im:
            return np.asarray(im.convert('RGB'))[:, :, ::-1].astype(np.int16)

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
            detail = context.run_recognition_direct(
                JRecognitionType.TemplateMatch,
                JTemplateMatch(template=[name], roi=roi, threshold=[threshold]), source)
            if detail is None or not detail.hit or detail.box is None:
                continue
            left, top, w, h = detail.box
            box = (left + x, top + y, w, h)
            if color_check(image, self.template(name), box, params['tolerance'], params['samples'], params['ratio']):
                return self.AnalyzeResult(box=box, detail={'algorithm': 'legacy_color_template', 'template': name})
        return None


def register(resource, image_dir):
    for name, callback in {'LegacyMultiColor': MultiColor(), 'LegacyColorTemplate': ColorTemplate(image_dir)}.items():
        if not resource.register_custom_recognition(name, callback):
            raise RuntimeError(f'注册识别失败: {name}')
