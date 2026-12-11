from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from maaplus import App, Tick
from PIL import Image

from yys.handlers.courtyard_sweep import pet_backyard_status, pet_house_status
from yys.navigation import Scene, create_navigator
from yys.persistence import Journal, journal_scope
from yys.replay_device import ReplayDevice, Step, load_frame
from yys.settings import Settings
from yys.tasks import register_daily_tasks

from .fakes import FakeDevice, Frame, evidence

FIXTURES = Path('tests/fixtures/live/courtyard_pets')
COURTYARD = FIXTURES / 'capture-courtyard.png'
HOUSE = FIXTURES / 'capture-house-gift.png'
OCCLUDED_HOUSE = FIXTURES / 'capture-house-obscured.png'
BACKYARD = FIXTURES / 'capture-backyard.png'
NO_INPUT = ((0, 0, 1280, 720),)
PET_CONTROLS = ((111, 315, 1169, 405),)
FOOD_CONTROLS = ((111, 170, 1169, 550),)
BACK = (26, 14, 63, 62)
BACKYARD_VALUE = {'food_placement_prompts': 2, 'pet_currency': 9, 'food_stock_verified': False}


def test_pet_options_default_to_no_navigation_or_journal_writes(fake_clock, tmp_path):
    settings = Settings()
    device = FakeDevice([Frame('court', evidence(('庭院灯笼', '加成')))], 'court', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['courtyard_sweep']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert not device.actions
    assert handler.result.status == 'skipped'
    assert Journal('courtyard_sweep', tmp_path).read() == {}


@pytest.mark.native
def test_house_gift_requires_uncovered_text_in_the_same_bubble():
    from yys.diagnostics import image_runtime

    def with_region(full, region, origin):
        with Image.open(full) as frame, Image.open(FIXTURES / region) as crop:
            image = frame.convert('RGB')
            image.paste(crop, origin)
            return np.asarray(image)[:, :, ::-1].copy()

    nav = create_navigator(Settings())
    with image_runtime(compact=True) as runtime:
        for pixels, expected in (
            (load_frame(HOUSE), 'visible'),
            (load_frame(OCCLUDED_HOUSE), 'occluded'),
            (with_region(HOUSE, 'capture-house-obscured-left.png', (338, 340)), 'occluded'),
        ):
            runtime.observe_frame(pixels, 'pet gift audit')
            tick = Tick(runtime, pixels)
            assert nav.detect(tick) is Scene.PET_HOUSE
            assert pet_house_status(tick) == {'gift': expected}
        rules = with_region(BACKYARD, 'capture-backyard-rules.png', (213, 101))
        runtime.observe_frame(rules, 'pet rules audit')
        assert pet_backyard_status(Tick(runtime, rules)) is None


@pytest.mark.native
@pytest.mark.parametrize('check_backyard', [True, False])
def test_pet_diagnostics_only_tap_verified_navigation(check_backyard, fake_clock, tmp_path):
    from yys.diagnostics import image_runtime

    defaults = Settings()
    settings = replace(defaults, courtyard_sweep=replace(defaults.courtyard_sweep,
        inspect_pet_house=True, inspect_pet_backyard=check_backyard))
    if check_backyard:
        steps = [
            Step(COURTYARD, click_in=(993, 417, 35, 47)),
            Step(HOUSE, click_in=(10, 601, 93, 106), forbid=PET_CONTROLS),
            Step(BACKYARD, click_in=BACK, forbid=FOOD_CONTROLS),
        ]
        expected = {'house': {'gift': 'visible'}, 'backyard': BACKYARD_VALUE}
    else:
        steps = [
            Step(BACKYARD, click_in=(7, 618, 90, 95), forbid=FOOD_CONTROLS),
            Step(OCCLUDED_HOUSE, click_in=BACK, forbid=PET_CONTROLS),
        ]
        expected = {'house': {'gift': 'occluded'}}
    steps.append(Step(COURTYARD, advance='hold', forbid=NO_INPUT))
    with image_runtime(compact=True) as recognition, journal_scope(tmp_path):
        device = ReplayDevice(recognition, steps, fake_clock, max_captures=35)
        with App.from_runtime(device, navigator=create_navigator(settings)) as app:
            handle, handler = register_daily_tasks(app, settings)['courtyard_sweep']
            handle.submit()
            app.run(interval=0, raise_on_failure=True)

    assert device.finished
    assert len(device.actions) == len(steps) - 1
    assert all(action.kind == 'click' and action.advanced for action in device.actions)
    assert handler.result.status == 'completed'
    assert handler.result.details == {'pets': expected}
    assert Journal('courtyard_sweep', tmp_path).read() == {}
