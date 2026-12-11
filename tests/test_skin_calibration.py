from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from yys.persistence import Journal, journal_scope
from yys.recognition import ColorTemplate, color_check, _could_pass_sampled_colors
from yys.ui.skin_calibration import battle_arrow, calibrate, click_courtyard_label


def test_transparent_grid_and_first_pixel_do_not_reject_visible_pixels(tmp_path):
    rgba = np.zeros((12, 12, 4), dtype=np.uint8)
    rgba[:, :, :3] = (200, 0, 0)
    rgba[8, 7] = (11, 55, 99, 255)
    Image.fromarray(rgba).save(tmp_path/'skin.png')
    template = ColorTemplate(tmp_path).template('skin.png')
    frame = np.zeros((24, 24, 3), dtype=np.uint8)
    frame[12, 12] = (99, 55, 11)
    for samples in (1, 9):
        assert color_check(frame, template, (5, 4, 12, 12), tolerance=0, samples=samples)
    assert _could_pass_sampled_colors(frame, template, 0, 9, .9)
    frame.fill(0)
    assert not color_check(frame, template, (5, 4, 12, 12), tolerance=0, samples=9)


@pytest.mark.native
def test_courtyard_route_reads_two_independent_frames_with_all_skin_templates_disabled(tmp_path, monkeypatch):
    from maaplus import Tick
    from yys.diagnostics import image_runtime, _inspection_image
    from yys.navigation import create_navigator, Scene
    from yys.settings import Settings
    path = next(Path('tests/fixtures/live/courtyard').glob('*.png'))
    pixels = _inspection_image(path.read_bytes())
    monkeypatch.setattr('yys.navigation.click_any', lambda *_: False)
    inputs = []
    with image_runtime(compact=True) as runtime, journal_scope(tmp_path):
        nav = create_navigator(Settings())
        action = next(action for scene, action in nav._links[Scene.COURTYARD] if scene is Scene.EXPLORE)
        original = Tick(runtime, pixels)
        monkeypatch.setattr(Tick, 'click_area', lambda self, box: inputs.append(tuple(box)) or True)
        assert not action(original) and not action(original) and not inputs
        assert action(Tick(runtime, pixels.copy(), original.context))
        assert len(inputs) == 1 and 680 < inputs[0][0] < 735
        result = calibrate(path.read_bytes, tmp_path)
        assert '探索' in result['labels']
        entry = Journal('skin_profile').read()['labels']['探索']
        assert entry['box'] == list(inputs[0]) and entry['png']
        assert click_courtyard_label(Tick(runtime, pixels.copy()))


def test_shape_fallback_rejects_uniform_and_ambiguous_corners():
    from yys.ui import locator
    arrow = Image.open(Path('resource/image') / locator('返回', '默认返回').template[0]).convert('RGB')
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    assert battle_arrow(frame) is None
    data = np.asarray(arrow)[:, :, ::-1]
    h, w = data.shape[:2]
    frame[18:18+h, 28:28+w] = data
    box = battle_arrow(frame)
    assert box and abs(box[0]-28) <= 2 and abs(box[1]-18) <= 2
    frame[90:90+h, 90:90+w] = data
    assert battle_arrow(frame) is None
