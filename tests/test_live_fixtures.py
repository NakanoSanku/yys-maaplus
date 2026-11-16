"""Real MaaFramework recognition on reviewed screenshots; never connects ADB."""
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
from .fixture_support import full_frame_paths, cropped_expectation

pytestmark = [pytest.mark.native, pytest.mark.skipif(
    os.environ.get('YYS_SKIP_NATIVE') == '1', reason='native MaaFramework explicitly unavailable'
)]


@pytest.fixture(scope='module')
def runtime():
    from yys.diagnostics import image_runtime
    try:
        with image_runtime() as native:
            yield native
    except (OSError, ImportError) as error:
        pytest.skip(f'native MaaFramework unavailable: {error}')


def test_promotion_close_is_title_gated(runtime):
    from maaplus import Tick
    from yys.ui.live import LiveUI
    for path in full_frame_paths():
        image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
        tick = Tick(runtime, image)
        if path.parent.name == 'promotion':
            assert tick.match(LiveUI.skin_promotion), path
            assert tick.match(LiveUI.skin_promotion_close), path
        elif path.parent.name in ('courtyard', 'explore'):
            assert not tick.match(LiveUI.skin_promotion), path


def test_explore_return_targets_arrow_not_adjacent_icon(runtime):
    from maaplus import Tick
    from yys.ui import locator
    for path in full_frame_paths():
        if path.parent.name not in ('explore', 'courtyard', 'promotion'):
            continue
        image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
        hit = Tick(runtime, image).match(locator('进入突破界面', '返回庭院'))
        assert bool(hit) == (path.parent.name == 'explore'), path
        if hit:
            assert hit.box[0] + hit.box[2] < 80


def test_specific_awakening_title_precedes_shared_spirit_challenge(runtime):
    from maaplus import Tick
    from yys.navigation import Scene, create_navigator
    from yys.settings import Settings
    from yys.ui import locator
    path = Path('tests/fixtures/live/awakening/20261112T151418_551378.png')
    image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    tick = Tick(runtime, image)
    assert tick.match(locator('御灵', '御灵挑战按钮'))  # Shared artwork is not a scene marker.
    assert create_navigator(Settings()).detect(tick) is Scene.AWAKENING


def test_sougenbi_title_rejects_shared_shikigami_icon(runtime):
    from maaplus import Tick
    from yys.navigation import Scene, create_navigator
    from yys.settings import Settings
    from yys.ui import locator
    for directory in ('awakening', 'sougenbi'):
        for path in Path('tests/fixtures/live', directory).glob('*.png'):
            image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
            tick = Tick(runtime, image)
            assert bool(tick.match(locator('业原火', '业原火式神录'))) == (directory == 'sougenbi')
            expected = Scene.SOUGENBI if directory == 'sougenbi' else Scene.AWAKENING
            assert create_navigator(Settings()).detect(tick) is expected


def test_solo_supports_verified_awakening_challenge(runtime):
    from maaplus import Tick
    from yys.tasks import find_task
    path = Path('tests/fixtures/live/awakening_cleanup/20261112T151952_268451.png')
    image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    assert find_task('solo').on_page(Tick(runtime, image))


def test_spirit_selected_three_on_all_captured_screens(runtime):
    from maaplus import Tick
    from yys.ui.live import LiveUI
    from yys.navigation import Scene, create_navigator
    from yys.settings import Settings
    for path in full_frame_paths():
        image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
        tick = Tick(runtime, image)
        hit = tick.match(LiveUI.spirit_three_selected)
        if path.name == '20261112T152501_574705.png':
            assert hit
        if hit:
            assert create_navigator(Settings()).detect(tick) is Scene.SPIRIT, path
        if path.name == '20261112T151707_094120.png':
            assert not hit  # visibly selected floor one


def test_reviewed_fixture_sets(runtime):
    from maaplus import Tick
    from maaplus.dev.fixtures import FixtureSet, assert_expected
    from yys.navigation import create_navigator
    from yys.settings import Settings
    from yys.ui import locator
    from yys.ui.live import LiveUI
    from yys.ui.ocr import OCR
    from yys.decisions.dungeons import parse_qiling_count
    for expected_path in Path('tests/fixtures/live').rglob('expected.json'):
        for fixture in FixtureSet(expected_path.parent):
            if not fixture.expected:
                continue
            image = np.asarray(Image.open(fixture.path).convert('RGB'))[:, :, ::-1].copy()
            tick = Tick(runtime, image)
            if 'crop' not in fixture.expected:
                scene = create_navigator(Settings()).detect(tick)
                assert (scene.name if scene else None) == fixture.expected['scene'], fixture.path
            for reference, expected in fixture.expected['locators'].items():
                group, key = reference.split('/', 1)
                from tools.round2_fixtures import marker as round2_marker
                if group == 'LiveUI':
                    marker = getattr(LiveUI, key)
                elif group == 'OCR':
                    marker = getattr(OCR, key)
                else:
                    marker = round2_marker(reference)
                if 'crop' in fixture.expected:
                    marker, expected = cropped_expectation(marker, expected, fixture.expected['crop'])
                expected = dict(expected)
                count = expected.pop('count', None)
                result = tick.match(marker)
                if count is not None:
                    # OCR noise on empty slots is expected; only the parsed count is asserted.
                    assert parse_qiling_count(result.text if result else '') == count, (fixture.path, reference)
                assert_expected(result, expected, box_tolerance=2)


def test_matrix_stamp_placement_in_every_cell_native(runtime):
    from maaplus import Tick
    from yys.handlers.raid import Cell
    from yys.handlers.raid import PERSONAL_AREAS
    from yys.handlers.raid import GUILD_STATUS_AREAS
    from yys.handlers.raid import read_cells
    for is_guild, areas in ((False, PERSONAL_AREAS), (True, GUILD_STATUS_AREAS)):
        for expected, filename in ((Cell.DEFEATED, '突破/已突破.png'), (Cell.FAILED, '突破/寮突/寮突失败.png')):
            canvas = Image.new('RGB', (1280, 720))
            with Image.open(Path('resource/image') / filename) as stamp:
                for x, y, width, height in areas:
                    canvas.paste(stamp, (x + 10, y + 10))
            pixels = np.asarray(canvas)[:, :, ::-1].copy()
            assert read_cells(Tick(runtime, pixels), guild=is_guild) == (expected,) * len(areas)


def test_personal_board_levels_select_keep_strategy(runtime):
    from maaplus import Tick
    from yys.handlers.raid import LEVEL_PRIORITY
    from yys.handlers.raid import Strategy
    from yys.handlers.raid import level_strategy
    from yys.ui import locator
    # Live board 2026-11-12: seven 57 级 and two 58 级 opponents.
    path = Path('tests/fixtures/live/personal/20261112T154418_080256.png')
    image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    tick = Tick(runtime, image)
    counts = {level: len(tick.match(locator('个人突破', f'jb{level}')).boxes) for level, _ in LEVEL_PRIORITY}
    assert counts == {57: 7, 58: 2, 56: 0, 55: 0, 59: 0, 60: 0}
    assert level_strategy(counts) is Strategy.KEEP

