"""Compare fresh game frames without issuing any device input."""

from math import ceil
from time import monotonic, sleep

import numpy as np
from PIL import Image


def _sample(image):
    if isinstance(image, Image.Image):
        image = np.asarray(image if image.mode == 'RGB' else image.convert('RGB'))
    if not isinstance(image, np.ndarray) or image.shape != (720, 1280, 3):
        return None
    return image[::8, ::8].astype(np.int16)


def frames_are_stable(previous, current, *, regions=()):
    """Allow small HUD animations while detecting changes across a scene."""
    first, second = _sample(previous), _sample(current)
    if not regions:
        return _samples_are_stable(first, second)
    if first is None or second is None:
        return False
    return all(_samples_are_stable(first[y//8:ceil((y+h)/8), x//8:ceil((x+w)/8)],
                                  second[y//8:ceil((y+h)/8), x//8:ceil((x+w)/8)],
                                  mean_limit=6, changed_limit=.15)
               for x, y, w, h in regions)


def _samples_are_stable(first, second, *, mean_limit=3, changed_limit=.04):
    if first is None or second is None:
        return False
    change = np.abs(first - second)
    return change.mean() <= mean_limit and (change.max(axis=2) > 16).mean() < changed_limit


def wait_for_stable_frame(capture, *, settle_seconds=0.0, interval_seconds=.30, timeout_seconds=4.0,
                          delay=sleep, stopping=None):
    def check_stopping():
        if stopping is not None and stopping():
            raise TimeoutError('已停止等待画面稳定')

    def pause(duration):
        if stopping is None:
            delay(duration)
            return
        for index in range(ceil(duration / .1)):
            check_stopping()
            delay(min(.1, duration - index * .1))

    check_stopping()
    if settle_seconds:
        pause(settle_seconds)
    deadline = monotonic() + timeout_seconds
    previous = None
    for _ in range(ceil(timeout_seconds / interval_seconds) + 1):
        check_stopping()
        if monotonic() >= deadline:
            break
        current = capture()
        sampled = _sample(current)
        if _samples_are_stable(previous, sampled):
            return current
        if sampled is not None:
            previous = sampled
        remaining = deadline - monotonic()
        if remaining <= 0:
            break
        pause(min(interval_seconds, remaining))
    raise TimeoutError('画面仍在变化，未取得连续两帧稳定截图')
