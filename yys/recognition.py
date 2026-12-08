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
_LARGE_PREPARATION_TEMPLATE = '准备和挑战/准备一.png'
_PREPARATION_TEMPLATES = frozenset(('准备和挑战/准备.png', _LARGE_PREPARATION_TEMPLATE))
_VICTORY_TEMPLATE = '结算/通用胜利结算.png'
_EXPLORATION_BOSS_TEMPLATE = '探索/大怪.png'
_EXPLORATION_PREFILTER_SHAPES = {'结算/数据统计.png': (711, 295), _EXPLORATION_BOSS_TEMPLATE: (438, 1270)}
_VICTORY_TILE_SIZE = 128
_VICTORY_TILE_SAMPLE_STEP = 4
_VICTORY_TILE_ALIGNMENT = 32
_VECTORIZED_INTEGRAL_MAX_AREA = 65_536
# Smaller search areas are cheaper to check directly with Maa.
_PROJECTION_MIN_AREA = {
    _VICTORY_TEMPLATE: 400_000,
    **{name: 200_000 for name in _PREPARATION_TEMPLATES},
}
_PROJECTION_WEIGHTS = 9, 10, 4
_PROJECTION_NORM_SQUARED = sum(weight * weight for weight in _PROJECTION_WEIGHTS)
_PROJECTION_PIXEL_MAX = 255 * sum(_PROJECTION_WEIGHTS)
_MOMENT_SUM_BITS = 25
_MOMENT_SUM_MASK = (1 << _MOMENT_SUM_BITS) - 1
_MOMENT_WINDOW_LIMIT = min(
    _MOMENT_SUM_MASK // _PROJECTION_PIXEL_MAX,
    ((1 << 64) - 1) // ((_PROJECTION_PIXEL_MAX ** 2 << _MOMENT_SUM_BITS) + _PROJECTION_PIXEL_MAX),
)
_NORMALIZED_CCOEFF = 5
_POPUP_TEMPLATES = frozenset((
    '公用/御魂满.png', '游戏弹窗处理/无体力.png', '游戏弹窗处理/断开游戏服务器.png',
    '游戏弹窗处理/战斗断线.png', '游戏弹窗处理/继续战斗.png', '游戏弹窗处理/正在连接.png',
    '游戏弹窗处理/游戏登录界面.png', '游戏弹窗处理/账号被顶.png', '游戏弹窗处理/过场插画.png',
    '六道椒图/购买万相赐福.png', '六道椒图/是否购买.png', '副本/契灵/购买鸣契石.png',
    '副本/契灵/不再提醒1.png', '副本/契灵/不再提醒2.png', '副本/契灵/契灵邀请.png', '副本/契灵/契灵邀请1.png',
    '副本/副本组队/自选御魂.png', '公用/自选御魂.png', '公用/默认邀请.png',
    '游戏弹窗处理/结算失败.png', '悬赏/悬赏封印.png', 'live/illustration_download_title.png',
))
_POPUP_MAX_SEARCH_AREA = 65_536
# Measurements on recorded frames favored rejection for these templates and search sizes.
_FIXED_TILED_SEARCH_ROWS = {
    ('结算/获得奖励.png', 654, 595): 112,
    ('阵容预设/预设滑块.png', 564, 519): 96,
}
_FIXED_SEARCH_PREFILTERS = frozenset((
    ('结算/获得奖励.png', 663, 298),
    ('一键每日/领取邮箱/无邮件.png', 95, 230),
    ('一键每日/领取邮箱/一键已读.png', 67, 342),
    ('一键每日/领取邮箱/删除已读.png', 67, 342),
    ('公用/通用确定按钮.png', 402, 524),
    ('六道椒图/放弃前行.png', 231, 486),
    ('六道椒图/放弃弹窗.png', 166, 415),
    ('公用/御魂满.png', 133, 392),
    ('六道椒图/100奖励.png', 163, 302),
    ('六道椒图/150奖励.png', 163, 302),
    ('六道椒图/椒图开启.png', 171, 189),
    ('六道椒图/椒图确定一.png', 171, 189),
    ('六道椒图/椒图开启一.png', 171, 189),
    ('结算/通用达摩奖励.png', 111, 126),
    ('结算/通用达摩奖励.png', 101, 145),
    ('结算/通用达摩奖励.png', 146, 151),
    ('结算/失败结算通用.png', 181, 202),
    ('结算/通关时间结算.png', 211, 413),
    ('副本/御灵/御灵结算.png', 93, 204),
    ('探索/探索按钮.png', 318, 441),
    ('一键每日/每周商店/友情页.png', 535, 133),
    ('一键每日/每周商店/神社.png', 143, 131),
    ('live/gallery_boss_label.png', 40, 860),
    ('live/boss_scroll_wechat.png', 103, 193),
    ('阴阳寮/寄养/进入结界.png', 147, 298),
    ('阴阳寮/寄养/寄养界面.png', 119, 205),
    ('一键每日/商店/登录礼包.png', 247, 207),
    ('一键每日/每周商店/全买.png', 234, 190),
    ('准备和挑战/秘闻挑战.png', 205, 231),
    ('阴阳寮/剩余时间.png', 74, 351),
    ('副本/地域鬼王/地鬼挑战按钮.png', 200, 245),
    ('阴阳寮/寄养/结界好友位.png', 120, 285),
    ('探索/探索主界面加成.png', 106, 541),
    ('悬赏/悬赏领取.png', 120, 1043),
))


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
    matching = None
    byte_channels = pixels.dtype == np.uint8
    for channel, (low, high) in enumerate(_color_bounds(color, tolerance)):
        values = pixels[..., channel]
        if byte_channels:
            if (low, high) == (0, 255):
                continue
            cond = _matching_byte_channel(values, low, high)
        else:
            cond = (values >= low) & (values <= high)
        if matching is None:
            matching = cond
        else:
            matching &= cond
    return np.ones(pixels.shape[:-1], dtype=bool) if matching is None else matching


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
    if rw == 0 and rh == 0:
        rx, ry, rw, rh = 0, 0, width, height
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
    return _color_recognition_detail(name, results)


def _color_recognition_detail(name, results):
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


def _could_pass_sampled_colors(image, template, tolerance, samples, ratio):
    height, width = template.shape[:2]
    rows = image.shape[0] - height + 1
    columns = image.shape[1] - width + 1
    matches = np.zeros((rows, columns), dtype=np.uint8)
    dx, dy = _sample_offsets(width, height, samples)
    # Count the same samples as color_check at every complete template origin.
    for x, y in zip(dx, dy):
        blue, green, red = map(int, template[y, x])
        color = (red << 16) | (green << 8) | blue
        matches += _matching_pixels(image[y:y + rows, x:x + columns], color, tolerance)
    return int(matches.max()) / samples >= max(.1, min(ratio, 1))


def _project_bgr(image):
    blue, green, red = _PROJECTION_WEIGHTS
    plane = np.multiply(image[..., 0], blue, dtype=np.uint16, casting='unsafe')
    plane += np.multiply(image[..., 1], green, dtype=np.uint16, casting='unsafe')
    plane += np.multiply(image[..., 2], red, dtype=np.uint16, casting='unsafe')
    return plane


def _integral_image(image, dtype=np.int64):
    integral = np.empty((image.shape[0] + 1, image.shape[1] + 1), dtype=dtype)
    integral[0, :] = 0
    integral[:, 0] = 0
    if image.size <= _VECTORIZED_INTEGRAL_MAX_AREA:
        # Small crops fit a vectorized pass in both directions.
        totals = integral[1:, 1:]
        np.cumsum(image, axis=1, dtype=dtype, out=totals)
        np.cumsum(totals, axis=0, out=totals)
        return integral
    # Accumulate both directions over contiguous rows to avoid a strided column pass.
    for y, row in enumerate(image, 1):
        totals = integral[y, 1:]
        np.cumsum(row, dtype=dtype, out=totals)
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
    squared_sums: np.ndarray | None

    def window_energy(self, height, width):
        sums = _window_sums(self.pixel_sums, height, width)
        if self.squared_sums is None:
            energy = (sums >> _MOMENT_SUM_BITS).view(np.int64)
            sums = np.bitwise_and(sums, _MOMENT_SUM_MASK, out=sums).view(np.int64)
        else:
            energy = _window_sums(self.squared_sums, height, width)
        energy *= height * width
        energy -= np.square(sums, out=sums)
        return energy


def _project_frame(image, fft_shape):
    pixels = _project_bgr(image)
    return _ProjectedFrame(
        np.fft.rfft2(pixels, s=fft_shape, axes=(0, 1)),
        _integral_image(pixels),
        _integral_image(np.square(pixels, dtype=np.int32)),
    )


def _project_frame_with_packed_sums(image, fft_shape):
    pixels = _project_bgr(image)
    # Store sums and squared sums in separate bit fields of one integral image.
    # Whole-image totals can wrap uint64. Rectangle subtraction recovers the exact
    # value because neither field overflows within a supported template window.
    moments = np.square(pixels, dtype=np.uint64)
    moments <<= _MOMENT_SUM_BITS
    moments |= pixels
    return _ProjectedFrame(np.fft.rfft2(pixels, s=fft_shape, axes=(0, 1)),
                           _integral_image(moments, np.uint64), None)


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


def _victory_origin_span(matches, start, stop, reach):
    # Each matching pixel can be up to reach pixels after the template origin.
    first = max(0, int(matches[0]) - reach)
    past_last = int(matches[-1]) + 1
    alignment = _VICTORY_TILE_ALIGNMENT
    # Round outward so nearby shapes reuse the same cached template spectrum.
    first = first // alignment * alignment
    past_last = (past_last + alignment - 1) // alignment * alignment
    return start + first, min(stop, start + past_last)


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
        energy = frame.window_energy(height, width)
        return bool(np.any((energy > 0) & (covariance >= energy * (self.energy * minimum_squared))))


class ColorTemplate(CustomRecognition):
    def __init__(self, image_dir: Path):
        super().__init__()
        self.image_dir = image_dir.resolve()
        # Each resource owns its templates and spectra. Fixed searches and
        # varying battle crops use separate, bounded caches.
        self.template = lru_cache(maxsize=128)(self._load_template)
        self._template_projection = lru_cache(maxsize=8)(self._build_projection)
        self._template_prefilter_projection = lru_cache(maxsize=48)(self._build_projection)
        self._preparation_projection = None

    def _load_template(self, name):
        path = (self.image_dir / name).resolve()
        if self.image_dir not in path.parents:
            raise ValueError('template outside image directory')
        with Image.open(path) as im:
            return np.asarray(im.convert('RGB'))[:, :, ::-1].astype(np.int16)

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

    def _could_match_victory(self, image, threshold, projection, tolerance):
        height, width = projection.height, projection.width
        project = _project_frame_with_packed_sums if height * width <= _MOMENT_WINDOW_LIMIT else _project_frame
        reach = SINGLE_COLOR_SAMPLE_SIZE - 1
        if min(height, width) <= reach:
            return projection.could_match(image, threshold, project)

        rows, columns = image.shape[:2]
        starts_y, starts_x = rows - height + 1, columns - width + 1
        blue, green, red = map(int, self.template(_VICTORY_TEMPLATE)[0, 0])
        color = (red << 16) | (green << 8) | blue
        area_limit = 5 * rows * columns // 7
        stride = _VICTORY_TILE_SAMPLE_STEP
        sample = _matching_pixels(image[:starts_y:stride, :starts_x:stride], color, tolerance)
        # Dense colors are cheaper to handle with one transform. Sparse colors can cover
        # many tiles while leaving most of each tile outside any eligible sample window.
        if np.count_nonzero(sample) * 5 >= sample.size:
            return projection.could_match(image, threshold, project)

        allowed = _matching_pixels(image[:starts_y + reach, :starts_x + reach], color, tolerance)
        tiles = []
        for top in range(0, starts_y, _VICTORY_TILE_SIZE):
            bottom = min(starts_y, top + _VICTORY_TILE_SIZE)
            for left in range(0, starts_x, _VICTORY_TILE_SIZE):
                right = min(starts_x, left + _VICTORY_TILE_SIZE)
                # Each possible top-left corner needs the first color in its 10×10 sample window.
                colors = allowed[top:bottom + reach, left:right + reach]
                color_rows = np.flatnonzero(colors.any(axis=1))
                if not color_rows.size:
                    continue
                color_columns = np.flatnonzero(colors.any(axis=0))
                y0, y1 = _victory_origin_span(color_rows, top, bottom, reach)
                x0, x1 = _victory_origin_span(color_columns, left, right, reach)
                tiles.append(image[y0:y1 + height - 1, x0:x1 + width - 1])

        # Use the full transform when overlap makes the tiled transforms comparably large.
        if sum(tile.shape[0] * tile.shape[1] for tile in tiles) > area_limit:
            return projection.could_match(image, threshold, project)
        for tile in tiles:
            projected = self._template_prefilter_projection(_VICTORY_TEMPLATE, tile.shape[:2])
            if projected is None or projected.could_match(tile, threshold, project):
                return True
        return False

    def _could_match_in_tiles(self, name, crop, score, *, rows, columns):
        try:
            height, width = self.template(name).shape[:2]
        except (OSError, ValueError):
            return True
        starts_y, starts_x = crop.shape[0] - height + 1, crop.shape[1] - width + 1
        if starts_y <= 0 or starts_x <= 0 or height * width > _MOMENT_WINDOW_LIMIT:
            return True
        # Tile the valid origins. The overlap covers the entire template at each tile's last origin.
        for y in range(0, starts_y, rows):
            for x in range(0, starts_x, columns):
                tile = crop[y:y + rows + height - 1, x:x + columns + width - 1]
                projection = self._template_prefilter_projection(name, tile.shape[:2])
                if projection is None or projection.could_match(tile, score, _project_frame_with_packed_sums):
                    return True
        return False

    def rejects_template(self, locator, crop, *, fixed_search=False):
        """Reject only configurations for which the correlation bound applies."""
        if (type(locator) is not JTemplateMatch or locator.method != _NORMALIZED_CCOEFF
                or locator.green_mask or locator.index != 0
                or not isinstance(locator.template, (list, tuple)) or len(locator.template) != 1
                or not isinstance(locator.threshold, (list, tuple)) or len(locator.threshold) != 1):
            return False
        name = locator.template[0]
        score = locator.threshold[0]
        height, width = crop.shape[:2]
        if type(score) not in (int, float) or not .8 <= score <= 1:
            return False
        exploration = _EXPLORATION_PREFILTER_SHAPES.get(name) == (height, width)
        if fixed_search:
            search = (name, height, width)
            if rows := _FIXED_TILED_SEARCH_ROWS.get(search):
                return not self._could_match_in_tiles(name, crop, score, rows=rows, columns=width)
            if search not in _FIXED_SEARCH_PREFILTERS:
                return False
        elif exploration and name == _EXPLORATION_BOSS_TEMPLATE:
            return not self._could_match_in_tiles(name, crop, score, rows=112, columns=224)
        elif not exploration and (name not in _POPUP_TEMPLATES or height * width > _POPUP_MAX_SEARCH_AREA):
            return False
        projection = self._template_prefilter_projection(name, (height, width))
        if projection is None:
            return False
        packed = projection.height * projection.width <= _MOMENT_WINDOW_LIMIT
        project = _project_frame_with_packed_sums if packed else _project_frame
        return not projection.could_match(crop, score, project)

    def _find(self, image, roi, params, match_template):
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
                    if projection is not None:
                        tolerance = params['tolerance']
                        samples, ratio = params.get('samples'), params.get('ratio')
                        if (name == _LARGE_PREPARATION_TEMPLATE and type(samples) is int and samples == 9
                                and type(ratio) in (int, float) and 0 < ratio <= 1
                                and type(tolerance) is int and 0 <= tolerance <= 255
                                and not _could_pass_sampled_colors(source, self.template(name), tolerance, samples, ratio)):
                            continue
                        if (name == _VICTORY_TEMPLATE and threshold >= .8 and params['samples'] == 1
                                and type(tolerance) is int and 0 <= tolerance <= 255):
                            possible = self._could_match_victory(source, threshold, projection, tolerance)
                        else:
                            projector = self._project_preparation_frame if name in _PREPARATION_TEMPLATES else _project_frame
                            possible = projection.could_match(source, threshold, projector)
                        if not possible:
                            continue
            detail = match_template(
                JTemplateMatch(template=[name], roi=roi, threshold=[threshold], method=_NORMALIZED_CCOEFF), source)
            if detail is None or not detail.hit or detail.box is None:
                continue
            left, top, w, h = detail.box
            box = (left + x, top + y, w, h)
            if color_check(image, self.template(name), box, params['tolerance'], params['samples'], params['ratio']):
                return {'box': box, 'detail': {'algorithm': 'legacy_color_template', 'template': name}}
        return None

    def match_fixed(self, image, locator, name, roi, match_template):
        """Run the same color check on the observed frame and send only template crops to Maa."""
        hit = self._find(image, roi, locator.custom_recognition_param, match_template)
        return _color_recognition_detail(name, () if hit is None else (hit,))

    def analyze(self, context, argv):
        hit = self._find(argv.image, tuple(argv.roi), json.loads(argv.custom_recognition_param),
                         lambda marker, crop: context.run_recognition_direct(JRecognitionType.TemplateMatch, marker, crop))
        return self.AnalyzeResult(**hit) if hit is not None else None


def register(resource, image_dir):
    templates = ColorTemplate(image_dir)
    for name, callback in {'LegacyMultiColor': MultiColor(), 'LegacyColorTemplate': templates}.items():
        if not resource.register_custom_recognition(name, callback):
            raise RuntimeError(f'注册识别失败: {name}')
    return templates
