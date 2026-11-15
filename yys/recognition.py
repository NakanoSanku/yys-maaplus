"""Application-owned callbacks. Never capture another frame or issue input here."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from maa.custom_recognition import CustomRecognition
from maa.pipeline import JRecognitionType, JTemplateMatch


def bgr(color):
    if isinstance(color, str):
        color = int(color.removeprefix('#'), 16)
    return np.array([color & 255, (color >> 8) & 255, (color >> 16) & 255], dtype=np.int16)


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
    crop = image[top:bottom, left:right, :3].astype(np.int16)
    yy, xx = np.nonzero(np.max(np.abs(crop - bgr(params['first'])), axis=2) <= tolerance)
    xx, yy = xx + left, yy + top
    for dx, dy, color in params['points']:
        valid = (xx + dx >= 0) & (xx + dx < width) & (yy + dy >= 0) & (yy + dy < height)
        xx, yy = xx[valid], yy[valid]
        samples = image[yy + dy, xx + dx, :3].astype(np.int16)
        valid = np.max(np.abs(samples - bgr(color)), axis=1) <= tolerance
        xx, yy = xx[valid], yy[valid]
        if not len(xx):
            return None
    if not len(xx):
        return None
    # Auto.js findMCs returned 25x25 around the anchor, not the sampled envelope.
    x, y = int(xx[0]), int(yy[0])
    return x, y, min(25, width - x), min(25, height - y)


class MultiColor(CustomRecognition):
    def analyze(self, context, argv):
        params = json.loads(argv.custom_recognition_param)
        count = max(1, int(params.get('macMax', params.get('max', 1))))
        work = argv.image.copy() if count > 1 else argv.image
        results = []
        for _ in range(count):
            box = multi_color(work, argv.roi, params)
            if box is None:
                break
            x, y = box[:2]
            if count > 1:
                box = (x, y, int(params.get('estimateWidth', 80)), int(params.get('estimateHeight', 12)))
            results.append({'box': box, 'detail': {'algorithm': 'legacy_multi_color', 'anchor': [x, y]}})
            if count > 1:
                rx, ry, rw, rh = argv.roi
                right = min(work.shape[1], rx + rw if rw else work.shape[1], x + max(10, int(params.get('maskWidth', 90))))
                bottom = min(work.shape[0], ry + rh if rh else work.shape[0], y + max(6, int(params.get('maskHeight', 18))))
                work[max(ry, y-4, 0):bottom, max(rx, x-4, 0):right] = 0
        if not results:
            return None
        if count == 1:
            return self.AnalyzeResult(box=results[0]['box'], detail=results[0]['detail'])
        return self.AnalyzeResult(box=results[0]['box'], detail={'$all': results, '$filtered': results})


def color_check(image, template, box, tolerance=30, samples=1, ratio=.7):
    """Port game.js isTemplateColorMatch, including its unusual 10x10 first-color search."""
    x, y, _, _ = box
    height, width = template.shape[:2]
    if x < 0 or y < 0 or x + width > image.shape[1] or y + height > image.shape[0]:
        return False
    if samples <= 1:
        patch = image[y:y + 10, x:x + 10, :3].astype(np.int16)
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
        for index, name in enumerate(params['templates']):
            threshold = params['thresholds'][min(index, len(params['thresholds']) - 1)]
            detail = context.run_recognition_direct(
                JRecognitionType.TemplateMatch,
                JTemplateMatch(template=[name], roi=tuple(argv.roi), threshold=[threshold]), argv.image)
            if detail is None or not detail.hit or detail.box is None:
                continue
            box = tuple(detail.box)
            if color_check(argv.image, self.template(name), box, params['tolerance'], params['samples'], params['ratio']):
                return self.AnalyzeResult(box=box, detail={'algorithm': 'legacy_color_template', 'template': name})
        return None


def register(resource, image_dir):
    for name, callback in {'LegacyMultiColor': MultiColor(), 'LegacyColorTemplate': ColorTemplate(image_dir)}.items():
        if not resource.register_custom_recognition(name, callback):
            raise RuntimeError(f'注册识别失败: {name}')
