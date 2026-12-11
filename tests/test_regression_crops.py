from pathlib import Path

import numpy as np
from maa.pipeline import JCustomRecognition, JTemplateMatch
from maaplus import Tick
from PIL import Image
import pytest

from tools.regression_harness import OutsideCrop, RegionalTick
from yys.diagnostics import image_runtime


WIDE = 'live/agency_reward_title.png'  # 268 × 56
TALL = '一键每日/每周商店/神社功勋商品入口.png'  # 134 × 79
TITLE = 'live/agency_list_title.png'  # 183 × 50
SHELF = '一键每日/每周商店/功勋货架标题.png'  # 190 × 28
CROP = (60, 90, 191, 58)
ROI = (56, 85, 340, 140)


def marker(kind, names, thresholds, roi=ROI):
    if kind == 'native':
        return JTemplateMatch(template=names, threshold=thresholds, roi=roi, order_by='Score')
    return JCustomRecognition(custom_recognition='LegacyColorTemplate', roi=roi, custom_recognition_param={
        'templates': names, 'thresholds': thresholds, 'ratio': .6, 'samples': 9, 'tolerance': 20,
    })


def candidates(mark):
    if isinstance(mark, JTemplateMatch):
        return mark.template, mark.threshold
    params = mark.custom_recognition_param
    return params['templates'], params['thresholds']


@pytest.fixture(scope='module')
def native():
    with image_runtime() as runtime:
        yield runtime


class RecordingRuntime:
    def __init__(self, native):
        self.native = native
        self.markers = []
        self.click_area = native.click_area

    def match(self, mark, image, **kwargs):
        self.markers.append(mark)
        return self.native.match(mark, image, **kwargs)


@pytest.mark.native
@pytest.mark.parametrize('kind', ['native', 'color'])
@pytest.mark.parametrize('thresholds,retained', [([.94], [.94]), ([.91, .92, .93, .94], [.92, .94])])
def test_mixed_templates_keep_order_thresholds_and_absolute_boxes(kind, thresholds, retained, native):
    names = [WIDE, TITLE, TALL, SHELF]
    mark = marker(kind, names, thresholds)
    frame = Image.new('RGB', (1280, 720))
    with Image.open(Path('resource/image') / TITLE) as art:
        frame.paste(art.convert('RGB'), (64, 94))
    pixels = np.asarray(frame)[:, :, ::-1].copy()
    x, y, w, h = CROP
    recorder = RecordingRuntime(native)
    tick = RegionalTick(recorder, np.ascontiguousarray(pixels[y:y+h, x:x+w]), CROP)
    assert tick.match(mark).box == (64, 94, 183, 50)
    local, = recorder.markers
    assert candidates(local) == ([TITLE, SHELF], retained)
    assert local.roi == (0, 0, w, h)
    if kind == 'color':
        assert {k: local.custom_recognition_param[k] for k in ('ratio', 'samples', 'tolerance')} == {
            'ratio': .6, 'samples': 9, 'tolerance': 20}
    assert candidates(mark) == (names, thresholds) and mark.roi == ROI
    assert Tick(recorder, pixels).match(mark).box == (64, 94, 183, 50)
    assert recorder.markers[-1] is mark


@pytest.mark.native
@pytest.mark.parametrize('kind', ['native', 'color'])
def test_clipped_template_misses_and_unobservable_candidates_remain_unknown(kind, native):
    recorder = RecordingRuntime(native)
    pixels = np.zeros((CROP[3], CROP[2], 3), dtype=np.uint8)
    tick = RegionalTick(recorder, pixels, CROP)
    with pytest.raises(OutsideCrop):
        tick.match(marker(kind, [WIDE, TALL], [.94]))
    assert not recorder.markers
    with pytest.raises(OutsideCrop):
        tick.match(marker(kind, [WIDE, TITLE], [.97, .93]))
    assert candidates(recorder.markers[-1]) == ([TITLE], [.93])
    assert not tick.match(marker(kind, [TITLE], [.93], roi=CROP))
