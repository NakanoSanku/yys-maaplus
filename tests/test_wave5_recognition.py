"""Native recognition and input replays for the reviewed December 10 frames."""
from pathlib import Path

import pytest
from maaplus import ExecutionContext, NavigationState, Tick

from yys.diagnostics import image_runtime
from yys.handlers.raid import Cell, read_guild_board
from yys.handlers.secret import dungeon_rows
from yys.navigation import Scene, create_navigator
from yys.settings import Settings
from yys.telemetry import parse_amount, sample
from yys.ui.screens.qiling.qiling_map import confirmed_target_count, observed_map_region
from yys.ui.screens.team.yokai_seal import CARD_STATUS_FIELDS, read_card

from .replay import ReplayDevice, Step, load_frame

LIVE = Path('tests/fixtures/live')
pytestmark = pytest.mark.native


@pytest.fixture(scope='module')
def native():
    with image_runtime(compact=True) as runtime:
        yield runtime


def captured(folder, name):
    return LIVE / folder / f'capture-wave5-{name}.png'


def drive_navigation(native, fake_clock, target, steps):
    navigator = create_navigator(Settings())
    device = ReplayDevice(native, steps, clock=fake_clock)
    context = ExecutionContext(task_name='副本巡检')
    for _ in range(9):
        frame = Tick(device, device.screenshot(), execution=context)
        if navigator.ensure(target, frame) is NavigationState.READY or device.finished:
            break
    assert device.finished
    return device.actions


@pytest.mark.parametrize(('target', 'entry', 'other_entry'), [
    (Scene.HERO_EXPERIENCE, (94, 339, 46, 143), (1080, 338, 61, 154)),
    (Scene.HERO_SKILL, (1080, 338, 61, 154), (94, 339, 46, 143)),
])
def test_hero_route_clicks_its_own_vertical_sign(native, fake_clock, target, entry, other_entry):
    lobby = captured('hero_trial', 'lobby')
    actions = drive_navigation(native, fake_clock, target, [
        Step(lobby, click_in=entry, forbid=(other_entry, (8, 590, 150, 129))),
        Step(lobby, advance='hold'),
    ])
    assert len(actions) == 1


def test_configured_hero_rejects_disabled_fujiwara_card(native, fake_clock):
    picker = captured('hero_trial', 'hero-picker')
    device = ReplayDevice(native, [Step(picker, advance='hold')], clock=fake_clock)
    context = ExecutionContext(task_name='英杰技能本')
    frame = Tick(device, device.screenshot(), execution=context)
    frame.state['hero_target'] = '藤原道长'
    with pytest.raises(RuntimeError, match='藤原道长未解锁'):
        create_navigator(Settings()).ensure(Scene.HERO_SKILL, frame)
    assert not device.actions


def test_secret_opening_must_close_before_list_targets_are_visible(native, fake_clock):
    opening = captured('secret_selection', 'race-opening-banner')
    clean = captured('secret_selection', 'clean-race-list')
    assert not dungeon_rows(Tick(native, load_frame(opening)))
    shown = dungeon_rows(Tick(native, load_frame(clean)))
    assert set(shown) == {'红叶的羁绊', '棺中奇梦', '汪道伏魔', '溯问鲤踪', '幽幡引魄', '花赠我心人', '蚀樱之羽', '且试新妆'}
    actions = drive_navigation(native, fake_clock, Scene.SECRET_SELECT, [
        Step(opening, click_in=(599, 673, 64, 24), forbid=((120, 136, 696, 496), (1112, 551, 155, 169))),
        Step(clean, advance='hold'),
    ])
    assert len(actions) == 1


def test_digui_back_confirms_drawer_is_gone_before_leaving_map(native, fake_clock):
    back = (21, 14, 59, 51)
    actions = drive_navigation(native, fake_clock, Scene.EXPLORE, [
        Step(captured('digui_map', 'hot-drawer-open'), click_in=back),
        Step(captured('digui_map', 'scroller-closed'), click_in=back),
        Step(captured('explore', 'bottom-new-badges'), advance='hold'),
    ])
    assert [action.frame for action in actions] == [0, 1]


def test_six_yokai_cards_expose_quotas_and_unavailable_states(native):
    tick = Tick(native, load_frame(captured('yokai_seal', 'six-card-lobby')))
    cards = {target: read_card(tick, target) for target in CARD_STATUS_FIELDS}
    assert {name for name, card in cards.items() if card.remaining == 2} == {'经验妖怪', '金币妖怪', '石距副本'}
    assert {name for name, card in cards.items() if card.unavailable} == {'愤怒的石距', '守护历练', '式神碎片'}


def test_wallet_and_qiling_empty_slots_use_observed_frames(native):
    tick = Tick(native, load_frame(captured('qiling', 'map-mixed-slots')))
    assert observed_map_region(tick) == '平安京'
    assert [confirmed_target_count(tick, index) for index in range(4)] == [0, 2, 0, 2]
    assert sample(tick) == {'鸣契石': (0, 1), '探查券': (1, 1), '体力': (39000, 1000)}
    flag = Tick(native, load_frame(captured('explore', 'wallet-red-flag')))
    assert sample(flag)['挑战券'] == (3871, 1)
    assert parse_amount('体力', '85/100') == (85, 1)
    assert parse_amount('体力', '1.0') is None


def test_guild_board_medals_are_not_failure_stamps(native):
    board = Tick(native, load_frame(captured('guild', 'board-zero-percent')))
    cells, _ = read_guild_board(board)
    assert cells and set(cells) == {Cell.AVAILABLE}
