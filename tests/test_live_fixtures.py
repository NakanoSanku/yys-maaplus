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


def reviewed_tick(runtime, folder, name, manifest):
    from maaplus import Tick
    with Image.open(folder / name) as screenshot:
        if crop := manifest[name].get('crop'):
            frame = Image.new('RGB', (1280, 720))
            frame.paste(screenshot, tuple(crop[:2]))
        else:
            frame = screenshot.convert('RGB')
    return Tick(runtime, np.asarray(frame)[:, :, ::-1].copy())


def test_individual_soul_floors_require_the_exact_tab_row_and_solo_button(runtime):
    from yys.dungeon_choices import SOLO_SEA_AND_SUN_STAGES
    from yys.handlers.solo import sea_or_sun_ready
    from yys.navigation import Scene, create_navigator, solo_challenge_page
    from yys.settings import Settings, SoloSettings
    from yys.steps import challenge_row_selected, ocr_rows
    from yys.ui.screens.soul.solo_challenge import SoloChallengeUI

    folder = Path('tests/fixtures/live/solo_sea_sun')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    navigator = create_navigator(Settings())
    expected_files = {
        **{f'永生之海{floor}层': f'sea-{floor}-rows.png' for floor in range(1, 4)},
        **{f'日轮之陨{floor}层': f'sun-{floor}-rows.png' for floor in range(1, 3)},
        '永生之海4层': 'capture-sea-4.png',
        '日轮之陨3层': 'capture-sun-3.png',
    }
    assert expected_files.keys() == SOLO_SEA_AND_SUN_STAGES.keys()

    def selected_rows(tick):
        rows = ocr_rows(tick.match(SoloChallengeUI.魂海日轮层数列表))
        return [text for text, box in rows if challenge_row_selected(tick, box, SoloChallengeUI.选中层数色带)]

    for stage, filename in expected_files.items():
        tick = reviewed_tick(runtime, folder, filename, manifest)
        assert selected_rows(tick) == [SOLO_SEA_AND_SUN_STAGES[stage][1]], filename
        assert SoloSettings(soul_stage=stage).soul_stage == stage
        if 'crop' in manifest[filename]:
            continue
        assert navigator.detect(tick) is Scene.SOUL_SELECTION
        assert not solo_challenge_page(tick), filename
        matching = [name for name, target in SOLO_SEA_AND_SUN_STAGES.items() if sea_or_sun_ready(tick, *target)]
        assert matching == [stage], filename
        x, y, _width, _height = tick.match(SoloChallengeUI.指定魂本单人挑战).box
        assert x > 1120 and y > 580  # The team button on these screens is left of this region.
    picker = reviewed_tick(runtime, folder, 'capture-soul-picker.png', manifest)
    assert not any(sea_or_sun_ready(picker, *target) for target in SOLO_SEA_AND_SUN_STAGES.values())
    eclipse = reviewed_tick(runtime, folder, 'sun-eclipse-rows.png', manifest)
    assert not selected_rows(eclipse)


def test_shrine_reads_protected_cards_without_selecting_them(runtime):
    from yys.ui.screens.inventory.shikigami_return import ShrineReturnUI

    folder = Path('tests/fixtures/live/shikigami_return')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    r_page = reviewed_tick(runtime, folder, 'capture-r-locked.png', manifest)
    assert r_page.match(ShrineReturnUI.R筛选已选)
    assert len(r_page.match(ShrineReturnUI.锁定图标).boxes) == 2
    for rarity, count in (('r', 0), ('ssr', 8)):
        tick = reviewed_tick(runtime, folder, f'{rarity}-locked-indicators.png', manifest)
        assert len(tick.match(ShrineReturnUI.锁定图标).boxes) == count
    for state, count in (('preview', 1), ('cleared', 0)):
        tick = reviewed_tick(runtime, folder, f'r-selection-{state}.png', manifest)
        assert tick.match(ShrineReturnUI.已选张数).text == f'已选{count}张'


def test_awakening_title_rejects_the_same_glyph_outside_the_title(runtime):
    from dataclasses import replace
    from maaplus import Tick
    from yys.ui import locator

    folder = Path('tests/fixtures/live/awakening_title')
    marker = locator('觉醒副本', '觉醒挑战界面')
    # Both crops start at (120, 0) in the emulator. Replay the real challenge and preparation first.
    canvas = Image.new('RGB', (1280, 720))
    with Image.open(folder / 'fire-kirin-10-challenge.png') as challenge:
        canvas.paste(challenge, (120, 0))
    tick = Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())
    assert tick.match(marker).box == (248, 25, 35, 34)
    glyph = canvas.crop((248, 25, 283, 59))
    with Image.open(folder / 'fire-kirin-10-preparation.png') as preparation:
        canvas.paste(preparation, (120, 0))
    assert not Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy()).match(marker)

    # A controlled relocation of the real 料 glyph distinguishes the two search regions.
    canvas.paste(glyph, (145, 25))
    tick = Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())
    assert tick.match(replace(marker, roi=(120, 0, 300, 90))).box == (145, 25, 35, 34)
    assert not tick.match(marker)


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


@pytest.mark.parametrize(('path', 'sougenbi_page', 'badge'), [
    ('sougenbi/20261112T151527_839954.png', True, False),  # 特权 tooltip covers the team badge
    ('spirit/20261112T151707_094120.png', False, True),
    ('awakening_cleanup/20261112T151952_268451.png', False, True),
])
def test_sougenbi_preset_requires_its_title_and_an_uncovered_badge(runtime, path, sougenbi_page, badge):
    from dataclasses import replace
    from maaplus import CONTINUE, Tick
    from yys.handlers.battle import BattleRun, Phase
    from yys.handlers.sougenbi import PRESET_ENTRY, SougenbiHandler
    from yys.settings import Settings
    from yys.tasks import find_task
    from yys.ui import locator

    with Image.open(Path('tests/fixtures/live', path)) as original:
        tick = Tick(runtime, np.asarray(original.convert('RGB'))[:, :, ::-1].copy())
    handler = SougenbiHandler(find_task('sougenbi'), replace(Settings().sougenbi, preset_enabled=True))
    assert handler.spec.on_page(tick) is sougenbi_page
    assert bool(tick.match(locator(*PRESET_ENTRY))) is badge
    tick.state['battle'] = run = BattleRun(phase=Phase.PRESET)
    assert handler(tick) is CONTINUE
    assert 'preset_application' not in tick.state
    assert run.phase is Phase.PRESET and not run.preset_applied
    # Even a previous gear/deployment receipt must return to the originating page.
    tick.state['preset_application'] = {'done': True}
    assert handler(tick) is CONTINUE
    assert run.preset_applied is sougenbi_page
    assert run.phase is (Phase.LOCK if sougenbi_page else Phase.PRESET)


def test_solo_supports_verified_awakening_challenge(runtime):
    from maaplus import Tick
    from yys.tasks import find_task
    path = Path('tests/fixtures/live/awakening_cleanup/20261112T151952_268451.png')
    image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    assert find_task('solo').on_page(Tick(runtime, image))


def test_secret_race_uses_adjacent_rewards_to_verify_the_numbered_rows(runtime):
    from maaplus import Tick
    from yys.handlers.secret import race_rows, selected_race_floor

    path = Path('tests/fixtures/live/secret/secret_challenge_20261113.png')
    with Image.open(path) as source:
        image = np.asarray(source.convert('RGB'))[..., ::-1].copy()
    tick = Tick(runtime, image)
    assert tuple(race_rows(tick)) == (1, 2, 3, 4)
    assert selected_race_floor(tick) == 1

    # Replay a conflicting number in the second card with all row positions intact.
    changed = image.copy()
    changed[370:388, 325:347] = image[505:523, 325:347]
    tick = Tick(runtime, changed)
    assert not race_rows(tick)
    assert selected_race_floor(tick) is None


def test_sougenbi_preset_selection_uses_the_named_rows(runtime):
    from maaplus import Tick
    from yys.presets import preset_label, preset_row_marker

    folder = Path('tests/fixtures/live/sougenbi_preset')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    for name in ('sougenbi-selected.png', 'other-team-selected.png', 'secret-group-selected.png'):
        expectation = manifest[name]
        with Image.open(folder / name) as picker:
            frame = Image.new('RGB', (1280, 720))
            frame.paste(picker, tuple(expectation['crop'][:2]))
        tick = Tick(runtime, np.asarray(frame)[..., ::-1].copy())
        if name != 'other-team-selected.png':
            group_name = '秘闻' if name == 'secret-group-selected.png' else '御魂'
            group = preset_label(tick, '预设组名', group_name)
            assert group and preset_row_marker(tick, '选中小组边框', group)
        if name != 'secret-group-selected.png':
            team = preset_label(tick, '预设队名', '业原火')
            assert team
            assert bool(preset_row_marker(tick, '选中队伍边框', team)) == (name == 'sougenbi-selected.png')
            assert preset_row_marker(tick, '御魂快捷更换', team) == (874, 163, 29, 29)


def test_digui_counts_only_open_challenge_slots(runtime):
    from maaplus import Tick
    from yys.handlers.digui import daily_slots

    folder = Path('tests/fixtures/live/digui_slots')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    cases = {'two-open.png': (2, True), 'after-shaolin.png': (1, True),
             'after-danxia.png': (0, True), 'collapsed.png': None}
    for name, expected in cases.items():
        with Image.open(folder / name) as slots:
            frame = Image.new('RGB', (1280, 720))
            frame.paste(slots, tuple(manifest[name]['crop'][:2]))
        tick = Tick(runtime, np.asarray(frame)[..., ::-1].copy())
        assert daily_slots(tick) == expected, name


@pytest.mark.parametrize('name', ['172345_660727.png', 'bounty-complete-entry.png'])
def test_bounty_entry_finds_both_badges_in_shifted_courtyard_position(runtime, name):
    from maaplus import Tick
    from yys.ui import locator

    folder = Path('tests/fixtures/live/bounty')
    fixture = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))[name]
    crop_x, crop_y, _, _ = fixture['crop']
    x, y, width, height = fixture['locators']['courtyard/悬赏封印入口']['box']
    # The Dec 5 courtyard capture placed the seal 77 px left and 17 px down.
    frame = Image.new('RGB', (1280, 720))
    with Image.open(folder / name) as badge:
        frame.paste(badge, (crop_x - 77, crop_y + 17))
    tick = Tick(runtime, np.asarray(frame)[..., ::-1].copy())
    assert tick.match(locator('courtyard', '悬赏封印入口')).box == (x - 77, y + 17, width, height)


def test_bounty_progress_accounts_for_all_four_visible_cards_and_collaboration(runtime):
    from maaplus import Tick
    from yys.handlers.bounty import unfinished_viewport

    with Image.open('tests/fixtures/live/bounty/bounty-open-7.png') as image:
        frame = np.asarray(image)[..., ::-1].copy()
    assert unfinished_viewport(Tick(runtime, frame)) == (((0, 8),), ((1, 12),), ((0, 10),), ((0, 6),))
    frame[448:521, 945:1160] = 0
    assert unfinished_viewport(Tick(runtime, frame)) is None


def test_digui_rank_emblem_confirms_each_hot_list_layout(runtime):
    from maaplus import Tick
    from yys.handlers.digui import page_marker

    folder = Path('tests/fixtures/live/digui_hot_list')
    name = 'third-rank.png'
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))[name]
    x, y, _, _ = manifest['crop']
    with Image.open(folder / name) as emblem:
        for shift, expected in ((0, (True, False)), (130, (False, False)), (266, (False, True))):
            frame = Image.new('RGB', (1280, 720))
            frame.paste(emblem, (x, y - shift))
            tick = Tick(runtime, np.asarray(frame)[..., ::-1].copy())
            assert tuple(bool(tick.match(page_marker(page))) for page in (0, 1)) == expected


def test_secret_matches_the_five_equipped_portraits_despite_different_order():
    from yys.handlers.roster_presets import gray_portrait, prepared_team_matcher

    folder = Path('tests/fixtures/live/secret_preset')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    samples = []
    for path in ('verified-deployed.png', 'equipped-roster.png'):
        frame = Image.new('RGB', (1280, 720))
        with Image.open(folder / path) as image:
            frame.paste(image, tuple(manifest[path]['crop'][:2]))
        samples.append(np.asarray(frame)[..., ::-1].copy())
    preview, equipped = samples
    portraits = tuple(gray_portrait(preview, x, 547, 60) for x in (315, 391, 467, 544, 621))
    matches = prepared_team_matcher(portraits)
    assert matches(equipped)
    duplicate = equipped.copy()
    duplicate[622:664, 1170:1212] = equipped[294:336, 1170:1212]
    assert not matches(duplicate)
    assert matches(equipped)
    assert not prepared_team_matcher((*portraits[:-1], portraits[0]))(equipped)


def test_investigation_preset_binds_the_team_name_to_the_same_row_as_its_soul_button(runtime):
    from maaplus import Tick
    from yys.presets import preset_label, preset_row_marker

    path = Path('tests/fixtures/live/investigation/investigation-team-picker-7.png')
    image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    tick = Tick(runtime, image)
    group = preset_label(tick, '探查预设组名', '契灵')
    team = preset_label(tick, '探查预设队名', '探查')
    assert group and team
    assert preset_row_marker(tick, '探查选中小组边框', group)
    assert preset_row_marker(tick, '探查选中队伍边框', team)
    assert preset_row_marker(tick, '探查御魂快捷更换', team) == (1058, 155, 29, 29)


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


def test_guild_preset_click_changes_the_highlight_to_the_requested_group(runtime):
    from maaplus import Tick
    from yys.presets import preset_label, preset_row_marker

    folder = Path('tests/fixtures/live/raid_preset')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    for name, selected in [('guild-six-paths-group.png', '六道'), ('guild-daily-group.png', '日常')]:
        frame = Image.new('RGB', (1280, 720))
        with Image.open(folder / name) as region:
            frame.paste(region, tuple(manifest[name]['crop'][:2]))
        tick = Tick(runtime, np.asarray(frame)[:, :, ::-1].copy())
        for group in ('六道', '日常'):
            label = preset_label(tick, '突破预设组名', group)
            assert label, (name, group)
            assert bool(preset_row_marker(tick, '突破选中小组边框', label)) == (group == selected)


def test_reviewed_fixture_sets(runtime):
    from maaplus import Tick
    from maaplus.dev.fixtures import FixtureSet, assert_expected
    from yys.navigation import create_navigator
    from yys.settings import Settings
    from yys.ui import locator
    from yys.ui.live import LiveUI
    from yys.ui.ocr import OCR
    from yys.decisions import parse_qiling_count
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
                text = expected.pop('text', None)
                result = tick.match(marker)
                if text is not None:
                    assert result.text == text, (fixture.path, reference)
                if count is not None:
                    # OCR noise on empty slots is expected; only the parsed count is asserted.
                    assert parse_qiling_count(result.text if result else '') == count, (fixture.path, reference)
                assert_expected(result, expected, box_tolerance=2)


def test_hyakki_reads_the_number_inside_the_live_slider(runtime):
    from maaplus import Tick
    from yys.ui.screens.hyakki.hyakki_throw import bean_slider

    folder = Path('tests/fixtures/live/hyakki')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    for count, x in ((1, 228), (5, 402), (10, 576)):
        name = f'slider-{count}-beans.png'
        frame = Image.new('RGB', (1280, 720))
        with Image.open(folder / name) as region:
            frame.paste(region, tuple(manifest[name]['crop'][:2]))
        tick = Tick(runtime, np.asarray(frame)[:, :, ::-1].copy())
        assert bean_slider(tick) == (count, (x, 657))


def test_exploration_preset_matches_names_and_gear_in_the_same_row(runtime):
    from maaplus import Tick
    from yys.presets import preset_label, preset_row_marker

    path = Path('tests/fixtures/live/exploration_preset/explore-daily-team.png')
    manifest = json.loads((path.parent / 'expected.json').read_text(encoding='utf-8'))
    x, y, _, _ = manifest[path.name]['crop']
    canvas = Image.new('RGB', (1280, 720))
    with Image.open(path) as region:
        canvas.paste(region, (x, y))
    tick = Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())
    group = preset_label(tick, '探索预设组名', '日常')
    assert group and preset_row_marker(tick, '探索选中小组边框', group)
    selected = preset_label(tick, '探索预设队名', '探索')
    next_team = preset_label(tick, '探索预设队名', '个突')
    assert selected and next_team
    assert preset_row_marker(tick, '探索选中队伍边框', selected)
    assert not preset_row_marker(tick, '探索选中队伍边框', next_team)
    assert preset_row_marker(tick, '探索御魂快捷更换', selected) == (827, 237, 29, 29)
    assert preset_row_marker(tick, '探索御魂快捷更换', next_team) == (827, 334, 29, 29)
    blended = preset_label(tick, '探索预设队名', '地鬼1悬赏', row_marker='探索御魂快捷更换',
                           compound=('地鬼', '悬赏'))
    compound_team = preset_label(tick, '探索预设队名', '地鬼悬赏')
    assert blended and compound_team
    assert preset_row_marker(tick, '探索御魂快捷更换', blended) == preset_row_marker(
        tick, '探索御魂快捷更换', compound_team)


def test_digui_resolves_full_team_name_and_distinguishes_popup_from_challenge(runtime):
    from maaplus import Tick
    from yys.handlers.digui import preset_challenge_page
    from yys.settings import preset_name
    from yys.presets import numbered_teams_at_top, preset_label, preset_row_marker
    from yys.ui import locator
    root = Path('tests/fixtures/live/digui_preset')
    records = json.loads((root / 'expected.json').read_text(encoding='utf-8'))
    canvas = Image.new('RGB', (1280, 720))

    def overlay(name):
        with Image.open(root / name) as crop:
            canvas.paste(crop, tuple(records[name]['crop'][:2]))
        return Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())

    assert preset_challenge_page(overlay('challenge-entry.png'))
    wanted = preset_name('【地鬼】/【悬赏】')
    before = overlay('daily-before-team.png')
    target = preset_label(before, '地鬼预设队名', wanted)
    assert target and not preset_row_marker(before, '地鬼选中队伍边框', target)
    tick = overlay('selected-team.png')
    group = preset_label(tick, '地鬼预设组名', '日常')
    target = preset_label(tick, '地鬼预设队名', wanted)
    assert group and preset_row_marker(tick, '地鬼选中小组边框', group)
    assert target and preset_row_marker(tick, '地鬼选中队伍边框', target) == (734, 340, 17, 26)
    assert preset_row_marker(tick, '地鬼御魂快捷更换', target) == (1072, 350, 29, 29)
    anchor = tick.match(locator('preset', '地鬼预设滑块')).box
    assert numbered_teams_at_top(tick, anchor)
    scrolled = tick.image.copy()
    scrolled[162:179, 772:784] = tick.image[258:275, 772:784]
    assert not numbered_teams_at_top(Tick(runtime, scrolled), anchor)
    assert tick.match(locator('digui_challenge', '地鬼挑战按钮'))
    assert not preset_challenge_page(tick)


def test_merit_route_separates_the_shrine_shelf_and_purchase_overlay(runtime):
    from types import SimpleNamespace
    from maaplus import MatchResult, NavigationState, Tick
    from yys.navigation import Scene, create_navigator
    from yys.settings import Settings
    from yys.ui import locator

    folder = Path('tests/fixtures/live/merit_shop')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    nav = create_navigator(Settings())
    actions = []

    def record(area, **kwargs):
        actions.append(tuple(area))
        return True

    def match(marker, pixels):
        return MatchResult(runtime.match(marker, pixels).detail, record)

    replay = SimpleNamespace(match=match, click_area=record)
    for name, scene, expected_actions in (
        ('shrine', Scene.SHRINE, [(685, 470, 134, 79)]),
        ('shelf-top', Scene.MERIT_SHOP, []),
        ('wind-bell', Scene.MERIT_SHOP_DIALOG, [(237, 115, 20, 16)]),
        ('gift-one', Scene.MERIT_SHOP_DIALOG, [(237, 115, 20, 16)]),
        ('gift-five', Scene.MERIT_SHOP_DIALOG, [(237, 115, 20, 16)]),
    ):
        file = name + '.png'
        canvas = Image.new('RGB', (1280, 720))
        with Image.open(folder / file) as region:
            canvas.paste(region, tuple(manifest[file]['crop'][:2]))
        tick = Tick(replay, np.asarray(canvas)[:, :, ::-1].copy())
        actions.clear()
        assert nav.detect(tick) is scene, file
        state = nav.ensure(Scene.MERIT_SHOP, tick)
        assert state is (NavigationState.READY if scene is Scene.MERIT_SHOP else NavigationState.WAITING)
        assert actions == expected_actions

    with Image.open(folder.parent / 'shrine/capture-wave4-shrine.png') as shrine:
        obscured_card = np.asarray(shrine.convert('RGB'))[:, :, ::-1].copy()
    obscured_card[469:570, 646:864] = 0
    first = Tick(replay, obscured_card)
    assert not first.match(locator('shrine', '功勋商店卡片'))
    assert first.match(locator('shrine', '功勋商店牌题'))
    assert nav.detect(first) is Scene.SHRINE
    actions.clear()
    assert nav.ensure(Scene.MERIT_SHOP, first) is NavigationState.WAITING
    assert actions == []
    second = Tick(replay, obscured_card.copy(), first.context)
    assert nav.ensure(Scene.MERIT_SHOP, second) is NavigationState.WAITING
    assert actions == [(675, 435, 162, 145)]


def test_merit_stock_prices_and_lock_labels_belong_to_the_same_card(runtime):
    from maaplus import Tick
    from yys.handlers.weekly_shop import dialog_quantity, merit_amount, merit_card, text_boxes
    from yys.ui import locator

    folder = Path('tests/fixtures/live/merit_shop')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))

    def observed(name):
        canvas = Image.new('RGB', (1280, 720))
        with Image.open(folder / name) as image:
            canvas.paste(image, tuple(manifest[name]['crop'][:2]))
        return Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())

    for frame, products in (
        ('shelf-top.png', [('功勋礼包', 7, 30, False), ('经验手札·中', 2, None, False)]),
        ('shelf-middle.png', [('奉为达摩', 1, 110, False), ('随机六星御魂', 2, 200, False)]),
        ('shelf-bottom.png', [('神秘的符咒', 2, 120, False), ('御行碎片礼包', 1, 200, False),
                              ('皮肤券', None, 10, True)]),
    ):
        tick = observed(frame)
        labels = list(text_boxes(tick.match(locator('merit_shop', '商品名称'))))
        assert merit_amount(tick, '余额') == 172
        for title, stock, price, locked in products:
            card = merit_card(labels, title)
            assert (card.stock, card.price, card.locked) == (stock, price, locked), title
        if frame == 'shelf-top.png':
            assert merit_card(labels, '御行碎片礼包') is None
    for frame, quantity, total in [('gift-one.png', 1, 30), ('gift-five.png', 5, 150), ('wind-bell.png', 10, 40)]:
        tick = observed(frame)
        assert dialog_quantity(tick, tick.match(locator('每周商店', '全买'))) == quantity
        assert merit_amount(tick, '付款总价') == total


def test_shelf_limits_belong_to_the_recognized_product_cards(runtime):
    from maaplus import Tick
    from yys.handlers.weekly_shop import shelf_limit
    from yys.ui import locator

    path = Path('tests/fixtures/live/weekly_shop_stock/medal-shelf.png')
    record = json.loads((path.parent / 'expected.json').read_text(encoding='utf-8'))[path.name]
    canvas = Image.new('RGB', (1280, 720))
    with Image.open(path) as shelf:
        canvas.paste(shelf, tuple(record['crop'][:2]))
    tick = Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())
    expected = {'神秘符咒': 1, '御行达摩': 1, '随机六星御魂': 1, '式神挑战券': 10, '奉为达摩': 2, '100体力': 1}
    for product, limit in expected.items():
        assert shelf_limit(tick, tick.match(locator('每周商店', product)).box) == limit, product


def test_matrix_stamp_placement_in_every_cell_native(runtime):
    from maaplus import Tick
    from yys.handlers.raid import Cell
    from yys.ui.screens.raid.personal_board import PERSONAL_AREAS
    from yys.ui.screens.raid.guild_board import GuildCells, GUILD_STATUS_AREAS
    from yys.handlers.raid import read_cells
    for is_guild, areas in ((False, PERSONAL_AREAS), (True, GUILD_STATUS_AREAS)):
        for expected, filename in ((Cell.DEFEATED, '突破/已突破.png'), (Cell.FAILED, '突破/寮突/寮突失败.png')):
            canvas = Image.new('RGB', (1280, 720))
            with Image.open(Path('resource/image') / filename) as stamp:
                for x, y, width, height in areas:
                    canvas.paste(stamp, (x + 10, y + 10))
            pixels = np.asarray(canvas)[:, :, ::-1].copy()
            tick = Tick(runtime, pixels)
            if is_guild:
                # The legacy matrix locators remain exported for the recognition workbench.
                assert all(tick.match(getattr(GuildCells, f'{expected.value}_{index}')) for index in range(8))
            else:
                assert read_cells(tick) == (expected,) * len(areas)


def test_scrolled_guild_boards_bind_stamps_and_clicks_to_full_cards(runtime, tmp_path):
    from dataclasses import replace
    from types import SimpleNamespace
    from maaplus import Tick
    from PIL import ImageFilter
    from yys.failure_images import FailureFrames
    from yys.handlers.guild import guild
    from yys.handlers.raid import Action, Cell, read_guild_board
    from yys.task_runtime import TaskRuntime
    from yys.ui import locator
    from yys.ui.screens.raid.guild_board import GuildStampUI

    trace = SimpleNamespace(assets_dir=tmp_path, run_id='guild-stamps')
    optimized = TaskRuntime(tasker=runtime.tasker, controller=runtime.controller, resource=runtime.resource,
                            debug=FailureFrames(trace), trace=None)
    folder = Path('tests/fixtures/live/guild')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    mixed = (Cell.AVAILABLE,) * 3 + (Cell.DEFEATED,) * 3
    cases = [('scrolled-mixed.png', mixed, False), ('scrolled-mixed.png', mixed, True),
             ('scrolled-bottom.png', (Cell.DEFEATED,) * 6, False)]
    for name, expected_cells, weak_right_corner in cases:
        frame = Image.new('RGB', (1280, 720))
        with Image.open(folder / name) as region:
            frame.paste(region, tuple(manifest[name]['crop'][:2]))
        if weak_right_corner:
            # Reproduce the weaker right-column corner match seen after a real scroll.
            right_edge = (744, 117, 795, 655)
            frame.paste(frame.crop(right_edge).filter(ImageFilter.GaussianBlur(1)), right_edge[:2])
        tick = Tick(runtime, np.asarray(frame)[:, :, ::-1].copy())
        cells, areas = read_guild_board(tick)
        assert read_guild_board(Tick(optimized, tick.image)) == (cells, areas)
        assert cells == expected_cells, (name, weak_right_corner)
        decision = guild(cells)
        if name == 'scrolled-mixed.png':
            assert decision.action is Action.ATTACK and decision.target == 0
            assert areas[0] == (514, 199, 190, 64)
        else:
            assert decision.action is Action.SCROLL and decision.target is None

    # A real seal outside the list was accepted by the original full-frame locator.
    # The scoped locator must still find it inside the board, and ignore it in the margin.
    x, y, w, h = 678, 470, 56, 54
    with Image.open(folder / 'scrolled-mixed.png') as region:
        dx, dy = manifest['scrolled-mixed.png']['crop'][:2]
        seal = region.crop((x-dx, y-dy, x-dx+w, y-dy+h))
    frame = Image.new('RGB', (1280, 720))
    frame.paste(seal, (220, 320))
    tick = Tick(runtime, np.asarray(frame)[:, :, ::-1].copy())
    marker = locator('寮突', '寮突_已突破')
    assert tick.match(replace(marker, roi=(0, 0, 1280, 720))).box == (220, 320, w, h)
    assert not tick.match(marker)

    # A candidate in another column must not block an absent result. The first and
    # last permitted starts in the correct card must reach the original matcher.
    for marker in (GuildStampUI.已突破印章, GuildStampUI.失败印章):
        with Image.open(Path('resource/image') / marker.template[0]) as stamp:
            for origin in ((660, 185), (730, 259)):
                frame = Image.new('RGB', (1280, 720))
                frame.paste(stamp, origin)
                image = np.asarray(frame)[:, :, ::-1].copy()
                assert Tick(runtime, image).match(marker).box == (*origin, *stamp.size)
                assert optimized.template_miss_in(marker, image, ((1000, 185, 71, 75),))
                assert not optimized.template_miss_in(marker, image, ((660, 185, 71, 75),))


def restored_live_crop(folder, name, background=None):
    folder = Path('tests/fixtures/live', folder)
    x, y, _, _ = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))[name]['crop']
    frame = background.copy() if background is not None else Image.new('RGB', (1280, 720))
    with Image.open(folder / name) as crop:
        frame.paste(crop, (x, y))
    return np.asarray(frame)[..., ::-1].copy()


def test_guild_failure_capture_dismisses_the_tooltip_and_opens_the_preset(runtime, monkeypatch):
    from dataclasses import replace
    from maaplus import ExecutionContext, Tick
    from yys.handlers.guild import GuildHandler, recovery_reading
    from yys.handlers.raid import Phase, read_raid_count
    from yys.settings import Settings
    from yys.tasks import find_task
    from yys.ui import locator
    from yys.ui.screens.raid.guild_board import RECOVERY_DISMISS

    with Image.open('tests/fixtures/live/guild/20261112T154444_053166.png') as background:
        covered = restored_live_crop('guild', 'recovery-tooltip-open.png', background)
        clear = restored_live_crop('guild', 'recovery-tooltip-dismissed.png', background)
    actions = []

    def click(_runtime, area, **kwargs):
        actions.append(tuple(area))
        return True

    monkeypatch.setattr(type(runtime), 'click_area', click)
    context = ExecutionContext('寮突')
    handler = GuildHandler(find_task('guild'), replace(Settings().guild, preset_enabled=True, preset='日常/个突'))

    tick = Tick(runtime, covered, context)
    assert read_raid_count(tick, locator('guild_board', '击败次数')) == (1, 6)
    assert recovery_reading(tick) == (296, '下一次数恢复00:04:56')
    handler(tick)
    assert handler.last_run.phase is Phase.BOARD
    assert actions == [RECOVERY_DISMISS]
    handler(Tick(runtime, clear, context))
    assert handler.last_run.phase is Phase.PRESET
    assert actions == [RECOVERY_DISMISS, (1208, 537, 38, 37)]


def test_guild_failure_capture_shows_targets_after_scrolling_even_if_one_column_misses(runtime, monkeypatch):
    from dataclasses import replace
    from maaplus import Tick
    from yys.handlers.guild import guild
    from yys.handlers.raid import Action, Cell, read_guild_board
    from yys.ui.screens.raid.guild_board import GuildCardUI

    before = restored_live_crop('guild', 'before-scroll-failed-row.png')
    after = restored_live_crop('guild', 'after-scroll-available-row.png')
    cells, _ = read_guild_board(Tick(runtime, before))
    assert cells == (Cell.FAILED, Cell.FAILED)
    assert guild(cells).action is Action.SCROLL
    assert read_guild_board(Tick(runtime, after))[0] == (Cell.AVAILABLE, Cell.AVAILABLE)

    monkeypatch.setattr(GuildCardUI, '右列亮卡', replace(GuildCardUI.右列亮卡, threshold=[0.84]))
    cells, areas = read_guild_board(Tick(runtime, after))
    assert cells == (Cell.AVAILABLE, Cell.UNKNOWN)
    decision = guild(cells)
    assert decision.action is Action.ATTACK and areas[decision.target] == (514, 301, 190, 64)


@pytest.mark.parametrize(('path', 'expected_scene'), [
    ('signin/mail-navigation-failure-frame-4.png', None),
    ('round3_courtyard_agency/20261112T162927_556451.png', 'COURTYARD_AGENCY'),
])
def test_dojo_back_rejects_agency_and_fortune_card_screens(runtime, path, expected_scene):
    from maaplus import Tick
    from yys.navigation import create_navigator
    from yys.settings import Settings
    from yys.ui.screens.dungeons.dojo_overview import DojoOverviewUI, _COURTYARD_ICON
    from .replay import load_frame

    tick = Tick(runtime, load_frame(Path('tests/fixtures/live') / path))
    assert tick.match(_COURTYARD_ICON)
    assert not tick.match(DojoOverviewUI.返回)
    scene = create_navigator(Settings()).detect(tick)
    assert (scene.name if scene else None) == expected_scene


def test_vehicle_failure_captures_use_the_back_arrow_before_the_guild_route(runtime, monkeypatch):
    from maaplus import ExecutionContext, NavigationState, Tick
    from yys.navigation import Scene, create_navigator
    from yys.settings import Settings
    from yys.ui.screens.dungeons.dojo_overview import DojoOverviewUI

    actions = []

    def click(_runtime, area, **kwargs):
        actions.append(tuple(area))
        return True

    monkeypatch.setattr(type(runtime), 'click_area', click)
    nav = create_navigator(Settings())
    context = ExecutionContext('寮突')
    for index, (name, scene) in enumerate((
        ('vehicle-workshop.png', Scene.VEHICLE_WORKSHOP),
        ('vehicle-library.png', Scene.VEHICLE_LIBRARY),
        ('vehicle-explore.png', Scene.VEHICLE_EXPLORE),
    )):
        frame = restored_live_crop('vehicle_navigation', name)
        tick = Tick(runtime, frame, context)
        if scene is Scene.VEHICLE_LIBRARY:
            assert not tick.match(DojoOverviewUI.返回)
        assert nav.detect(tick) is scene
        assert nav.ensure(Scene.GUILD_BREAKTHROUGH, tick) is NavigationState.WAITING
        assert len(actions) == index
        assert nav.ensure(Scene.GUILD_BREAKTHROUGH, Tick(runtime, frame, context)) is NavigationState.WAITING
        assert actions == [(24, 18, 35, 38)] * (index + 1)


def test_personal_board_levels_select_keep_strategy(runtime):
    from maaplus import Tick
    from yys.handlers.personal import LEVEL_PRIORITY
    from yys.handlers.raid import Strategy
    from yys.handlers.personal import level_strategy
    from yys.ui import locator
    # Live board 2026-11-12: seven 57 级 and two 58 级 opponents.
    path = Path('tests/fixtures/live/personal/20261112T154418_080256.png')
    image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    tick = Tick(runtime, image)
    counts = {level: len(tick.match(locator('个人突破', f'jb{level}')).boxes) for level, _ in LEVEL_PRIORITY}
    assert counts == {57: 7, 58: 2, 56: 0, 55: 0, 59: 0, 60: 0}
    assert level_strategy(counts) is Strategy.KEEP



def test_static_preset_corners_and_single_purchase_overlay(runtime):
    from maaplus import Tick
    from yys.navigation import Scene, create_navigator
    from yys.settings import Settings
    from yys.ui import locator

    nav = create_navigator(Settings())
    root = Path('tests/fixtures/live')
    for dirname, file, expected in (
        ('investigation', 'investigation-team-picker-7.png', (1113, 438)),
        ('digui_preset', 'selected-team.png', (1127, 440)),
        ('raid_preset', 'personal-selected-team.png', (1153, 468)),
        ('exploration_preset', 'explore-daily-team.png', (882, 521)),
        ('weekly_shop_purchase', 'medals-single-amulet.png', None),
        ('weekly_shop_purchase', 'medals-multiple-challenges.png', None),
    ):
        folder = root / dirname
        manifest = json.loads((folder / 'expected.json').read_text(encoding='utf8'))[file]
        canvas = Image.new('RGB', (1280, 720))
        with Image.open(folder / file) as image:
            canvas.paste(image, tuple(manifest.get('crop', (0, 0))[:2]))
        tick = Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())
        if expected:
            assert tick.match(locator('preset', '预设轨道底角')).box[:2] == expected, file
        assert nav.detect(tick) is (Scene.PRESET if expected else Scene.SHOP_DIALOG), file


@pytest.mark.parametrize('folder,filename,expected', [
    ('courtyard', '20261112T151027_589417.png', {'金币': (51790000, 10000), '勾玉': (221, 1), '体力': (31000, 1000)}),
    ('explore', '20261112T151048_218955.png', {'挑战券': (3831, 1), '突破券': (10, 1), '体力': (31000, 1000)}),
    ('personal', '20261112T154418_080256.png', {'突破券': (11, 1)}),
    ('merit_shop', 'shelf-top.png', {'功勋': (172, 1)}),
])
def test_topbar_resources_on_genuine_frames(runtime, folder, filename, expected):
    from maaplus import Tick
    from yys.telemetry import sample
    folder = Path('tests/fixtures/live') / folder
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))[filename]
    frame = Image.new('RGB', (1280, 720))
    with Image.open(folder / filename) as image:
        frame.paste(image, tuple(manifest.get('crop', (0, 0))[:2]))
    assert sample(Tick(runtime, np.asarray(frame)[:, :, ::-1].copy())) == expected
