"""Lossless regional fixtures retain original coordinates in their annotations."""
from copy import deepcopy
import json
from pathlib import Path
import numpy as np
from PIL import Image


def full_frame_paths():
    for manifest in Path('tests/fixtures/live').rglob('expected.json'):
        for name, expectation in json.loads(manifest.read_text(encoding='utf-8')).items():
            if 'crop' not in expectation:
                yield manifest.parent / name


def cropped_expectation(marker, expected, crop):
    x, y, width, height = crop
    marker = deepcopy(marker)
    left, top, rw, rh = marker.roi
    right = min(left + rw, x + width)
    bottom = min(top + rh, y + height)
    left = max(left, x)
    top = max(top, y)
    if right <= left or bottom <= top:
        raise AssertionError('Asserted locator does not overlap fixture crop')
    marker.roi = (left - x, top - y, right - left, bottom - top)
    expected = dict(expected)
    if 'box' in expected:
        bx, by, bw, bh = expected['box']
        expected['box'] = [bx - x, by - y, bw, bh]
    return marker, expected
