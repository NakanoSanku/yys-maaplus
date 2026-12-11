from pathlib import Path

import numpy as np
from PIL import Image
import pytest

from tools.regression_harness import RegionalTick
from yys.diagnostics import image_runtime
from yys.soul_detail import SoulDetailReader


@pytest.mark.native
def test_equipped_soul_detail_reads_two_real_crops_with_distinct_main_stats():
    fixtures = Path('tests/fixtures/live/soul_inventory')
    expected = [
        (1, ('攻击', 486), (('攻击', 44), ('攻击加成', 3), ('速度', 3), ('暴击', 14))),
        (2, ('攻击加成', 55), (('生命', 94), ('防御', 9), ('暴击', 8), ('暴击伤害', 11))),
    ]
    with image_runtime(compact=True) as runtime:
        for slot, main, substats in expected:
            runtime.tasker.clear_cache()
            with Image.open(fixtures / f'wave5-equipped-detail-{slot}.png') as source:
                image = np.asarray(source.convert('RGB'))[:, :, ::-1].copy()
            tick = RegionalTick(runtime._recognizer, image, (809, 41, 340, 324))
            result = SoulDetailReader().read(tick)
            assert result is not None
            assert (result.slot, result.set_name, result.stars, result.level) == (slot, '破势', 6, 15)
            assert result.equipped and result.main == main and result.substats == substats
