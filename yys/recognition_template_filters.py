"""Numerical filters and color verification for legacy template matching."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np


SINGLE_COLOR_SAMPLE_SIZE = 10
_VECTORIZED_INTEGRAL_MAX_AREA = 65_536
_PROJECTION_WEIGHTS = 9, 10, 4
_PROJECTION_NORM_SQUARED = sum(weight * weight for weight in _PROJECTION_WEIGHTS)
_PROJECTION_PIXEL_MAX = 255 * sum(_PROJECTION_WEIGHTS)
_MOMENT_SUM_BITS = 25
_MOMENT_SUM_MASK = (1 << _MOMENT_SUM_BITS) - 1
_MOMENT_WINDOW_LIMIT = min(
    _MOMENT_SUM_MASK // _PROJECTION_PIXEL_MAX,
    ((1 << 64) - 1) // ((_PROJECTION_PIXEL_MAX ** 2 << _MOMENT_SUM_BITS) + _PROJECTION_PIXEL_MAX),
)


@lru_cache(maxsize=256)
def _sample_offsets(width, height, samples):
    size = math.ceil(math.sqrt(samples))
    points = [(math.floor((c + 1) * (width - 1) / (size + 1) + .5),
               math.floor((r + 1) * (height - 1) / (size + 1) + .5))
              for r in range(size) for c in range(size)][:samples]
    return np.asarray(points, dtype=np.intp).T


def _visible_samples(template, samples):
    height, width = template.shape[:2]
    if samples == 1:
        dx, dy = np.array([0]), np.array([0])
    else:
        dx, dy = _sample_offsets(width, height, samples)
    if template.shape[2] == 4:
        visible = template[dy, dx, 3] >= 128
        dx, dy = dx[visible], dy[visible]
        if not dx.size:
            ys, xs = np.nonzero(template[:, :, 3] >= 128)
            if xs.size:
                selected = np.linspace(0, len(xs) - 1, min(samples, xs.size), dtype=int)
                dx, dy = xs[selected], ys[selected]
    return dx, dy


def color_check(image, template, box, tolerance=30, samples=1, ratio=.7):
    """Port game.js isTemplateColorMatch, including its unusual 10x10 first-color search."""
    x, y, _, _ = box
    height, width = template.shape[:2]
    if x < 0 or y < 0 or x + width > image.shape[1] or y + height > image.shape[0]:
        return False
    dx, dy = _visible_samples(template, max(1, samples))
    if not dx.size:
        return False
    if samples <= 1:
        left, top = x + dx[0], y + dy[0]
        patch = image[top:top + SINGLE_COLOR_SAMPLE_SIZE, left:left + SINGLE_COLOR_SAMPLE_SIZE, :3].astype(np.int16)
        return bool(np.any(np.max(np.abs(patch - template[dy[0], dx[0], :3]), axis=2) <= tolerance))
    actual = image[y + dy, x + dx, :3].astype(np.int16)
    expected = template[dy, dx, :3]
    matches = np.count_nonzero(np.all(np.abs(actual - expected) <= tolerance, axis=1))
    return matches / len(dx) >= max(.1, min(ratio, 1))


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
