"""Recognition observations, cache keys, and native ROI conversion."""

from dataclasses import asdict, dataclass, fields, replace
from json import dumps

import numpy as np
from maa.define import Rect
from maa.pipeline import JCustomRecognition, JOCR, JTemplateMatch

from .recognition import SINGLE_COLOR_SAMPLE_SIZE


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


@dataclass(slots=True)
class _FrameObservation:
    image: np.ndarray
    key: tuple[tuple[int, ...], np.dtype, bytes]
    regions: dict[tuple[int, int, int, int], bytes]
    pixels: np.ndarray
    changed: tuple[int, int, int, int] | None = None
    previous_regions: dict | None = None


def _changed_bounds(before, after):
    """Find a rectangle containing every changed pixel, in original screenshot coordinates."""
    height, width, channels = after.shape
    if not before.flags.c_contiguous or not after.flags.c_contiguous:
        return 0, 0, width, height
    row_bytes = width * channels
    unit = np.uint64 if row_bytes % 8 == 0 else np.uint8
    previous_rows = before.reshape(height, row_bytes).view(unit)
    current_rows = after.reshape(height, row_bytes).view(unit)
    rows = np.flatnonzero(np.any(previous_rows != current_rows, axis=1))
    if not rows.size:
        return None
    top, bottom = int(rows[0]), int(rows[-1]) + 1
    if bottom - top > height // 4:
        return 0, top, width, bottom
    columns = np.flatnonzero(np.any(before[top:bottom] != after[top:bottom], axis=(0, 2)))
    return int(columns[0]), top, int(columns[-1]) + 1, bottom


@dataclass(frozen=True)
class _TemplateGroupMatch:
    index: int | None = None
    box: tuple[int, int, int, int] | None = None
    boxes: tuple[tuple[int, int, int, int], ...] = ()


def _covering_region(regions):
    left = min(x for x, _, _, _, _ in regions)
    top = min(y for _, y, _, _, _ in regions)
    right = max(x + width for x, _, width, _, _ in regions)
    bottom = max(y + height for _, y, _, height, _ in regions)
    return left, top, right - left, bottom - top, 0


def _template_group_result(branch, count, x, y):
    if not isinstance(branch, dict) or branch.get('algorithm') != 'Or':
        return None
    children = branch.get('detail')
    if not isinstance(children, list) or not 0 < len(children) <= count + 1:
        return None
    if any(not isinstance(child, dict) for child in children):
        return None
    if any(child.get('algorithm') != 'TemplateMatch' or child.get('box') is not None for child in children[:-1]):
        return None
    index = len(children) - 1
    last = children[-1]
    if index == count:
        return _TemplateGroupMatch() if last.get('algorithm') == 'DirectHit' and last.get('box') == [0, 0, 1, 1] else None
    box = last.get('box')
    detail = last.get('detail')
    if (last.get('algorithm') != 'TemplateMatch' or not isinstance(box, list) or len(box) != 4
            or box != branch.get('box') or not isinstance(detail, dict)):
        return None

    def absolute(local):
        left, top, width, height = local
        return left + x, top + y, width, height

    filtered = detail.get('filtered')
    if not isinstance(filtered, list) or any(not isinstance(item, dict) or not isinstance(item.get('box'), list)
                                            or len(item['box']) != 4 for item in filtered):
        return None
    best = absolute(box)
    return _TemplateGroupMatch(index, best, tuple(absolute(item['box']) for item in filtered) or (best,))
