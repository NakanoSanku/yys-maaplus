"""Native replay and cross-scene checks for the December client captures."""
from dataclasses import replace
from pathlib import Path

import pytest
from maa.pipeline import JOCR
from maaplus import App, Tick

from yys.diagnostics import image_runtime
from yys.handlers.common import Status
from yys.handlers.delegation import candidates, current_capacity, departure_cost, detail_resources, mission_list, mission_rank
from yys.navigation import Scene, create_navigator
from yys.persistence import Journal, journal_scope
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.telemetry import sample
from yys.ui import locator
from yys.ui.screens.courtyard.explore import ExploreUI, amount_after_wallet_icon
from yys.ui.screens.exploration.delegation import DelegationUI
from yys.ui.screens.guild.guild_activities import GuildActivitiesUI
from yys.ui.skin_calibration import calibrate

from .replay import ReplayDevice, Step, load_frame


pytestmark = pytest.mark.native
LIVE = Path('tests/fixtures/live')
DELEGATION = LIVE / 'delegation'
EXPLORE = DELEGATION / 'capture-wave4-explore.png'
LIST = DELEGATION / 'capture-wave4-delegation-list.png'
TOWN = LIVE / 'town/capture-wave4-town-sakura.png'
BARRIER = LIVE / 'barrier/capture-wave4-barrier-beach.png'


@pytest.fixture(scope='module')
def native():
    with image_runtime(compact=True) as runtime:
        yield runtime


def test_town_and_courtyard_have_separate_scene_predicates_and_skin_controls(native):
    nav = create_navigator(Settings())
    town = Tick(native, load_frame(TOWN))
    assert town.match(locator('庭院灯笼', '加成'))
    assert nav.is_scene(Scene.TOWN, town)
    assert not nav._has_scene_marker(Scene.COURTYARD, town)
    night = Tick(native, load_frame(LIVE / 'viewport_recovery/capture-viewport-night.png'))
    assert nav.is_scene(Scene.COURTYARD, night)
    assert not nav._has_scene_marker(Scene.TOWN, night)
    barrier = Tick(native, load_frame(BARRIER))
    assert nav.is_scene(Scene.BARRIER, barrier)
    assert barrier.match(locator('barrier', '结界卡文字')).text == '結界卡'
    assert barrier.match(locator('barrier', '式神育成文字')).text == '式神育成'
    shrine = Tick(native, load_frame(LIVE / 'shrine/capture-wave4-shrine.png'))
    assert nav.is_scene(Scene.SHRINE, shrine)
    assert shrine.match(locator('每周商店', '功勋商店')).box == (703, 430, 105, 27)
    assert shrine.match(locator('shrine', '神社页签')).box == (1181, 418, 34, 37)


def test_skin_calibration_preserves_entries_from_the_other_scene(tmp_path):
    assert '庭院' in calibrate(TOWN.read_bytes, tmp_path)['labels']
    assert set(calibrate(BARRIER.read_bytes, tmp_path)['labels']) == {'结界卡', '式神育成'}
    labels = Journal('skin_profile', tmp_path).read()['labels']
    assert labels['庭院']['box'] == [1005, 218, 91, 86]
    assert labels['结界卡']['box'] == [891, 302, 29, 83]
    assert labels['式神育成']['box'] == [601, 301, 25, 84]


def test_guild_hall_widgets_and_shrine_tab_have_separate_hitboxes(native):
    from yys.handlers.guild_daily import confirmation, offer

    ui = GuildActivitiesUI
    nav = create_navigator(Settings())
    hall = Tick(native, load_frame(LIVE / 'guild_slacking/capture-guild-slacking-empty.png'))
    assert nav.detect(hall) is Scene.GUILD
    assert hall.match(ui.祈愿入口).box == (968, 674, 57, 28)
    assert hall.match(ui.神社入口).box == (869, 672, 60, 29)
    assert hall.match(ui.结界入口).box == (1070, 676, 58, 29)
    assert hall.match(ui.狩猎战入口).box == (33, 165, 63, 23)
    assert not hall.match(ui.清单) and confirmation(hall, 'donation', '勋章', '', '') is None
    shrine = Tick(native, load_frame(LIVE / 'shrine/capture-wave4-shrine.png'))
    assert nav.detect(shrine) is Scene.SHRINE
    assert shrine.match(locator('shrine', '祈愿页签'))
    assert shrine.match(locator('shrine', '道馆卡片'))
    assert not shrine.match(ui.祈愿入口)
    assert not shrine.match(ui.清单) and not shrine.match(ui.确认详情)
    wish = Tick(native, load_frame(LIVE / 'guild_activities/capture-wave4-guild-wish.png'))
    assert nav.detect(wish) is Scene.GUILD_WISH
    assert not nav._has_scene_marker(Scene.GUILD_INFO, wish)
    assert wish.match(ui.祈愿搜索).text == '按昵称搜索'
    assert wish.match(ui.发布心愿).box == (951, 598, 44, 56)
    assert offer(wish, 'wish', '不见岳', rank='SSR') == ('tab', (951, 598, 44, 56), 0, '')
    assert wish.match(ui.祈愿页签已选).box == (1182, 253, 35, 68)
    assert wish.match(ui.清单) and not wish.match(ui.确认详情)


def test_exploration_wallet_reads_each_column_relative_to_its_icon(native):
    image = load_frame(EXPLORE)
    tick = Tick(native, image)
    assert sample(tick) == {'挑战券': (3871, 1), '突破券': (21, 1), '体力': (39000, 1000)}
    ticket = tick.match(ExploreUI.顶栏突破券图标)
    assert tick.match(amount_after_wallet_icon(ticket.box)).text == '21/30'
    assert tick.match(ExploreUI.六道之门入口).box == (925, 642, 45, 40)

    legacy = Tick(native, load_frame(LIVE / 'explore/20261112T151048_218955.png'))
    assert sample(legacy) == {'挑战券': (3831, 1), '突破券': (10, 1), '体力': (31000, 1000)}
    two_columns = image.copy()
    two_columns[:65, 478:652] = 0
    assert sample(Tick(native, two_columns)) == {'突破券': (21, 1), '体力': (39000, 1000)}


def test_modern_delegation_uses_card_rows_and_never_treats_stars_as_names(native):
    ui = DelegationUI
    tick = Tick(native, load_frame(LIST))
    page = mission_list(tick)
    assert [(row.name, row.cost, row.slots) for row in page] == [
        ('捡到的宝石', 200, 4), ('接送弥助', 100, 4), ('奇怪的痕迹', 100, 4), ('伊吹的藤球', 100, 5),
    ]
    assert [mission_rank(row, ('达摩', '碎片'), 100) for row in page] == [None, None, 1, 0]
    unrestricted = JOCR(roi=(980, 199, 105, 36), only_rec=True, expected=['^999999$'])
    assert tick.match(unrestricted).text == '999999'
    assert not tick.match(ui.详情任务名)

    detail = Tick(native, load_frame(DELEGATION / 'capture-wave4-delegation-detail.png'))
    assert detail_resources(detail) == (200, 4)
    assert detail.match(ui.详情奖励金币) and detail.match(ui.详情奖励经验)
    assert current_capacity(detail, 4) is None
    roster = Tick(native, load_frame(DELEGATION / 'capture-wave4-delegation-candidates.png'))
    assert departure_cost(roster) == 200 and current_capacity(roster, 4) == (0, 4)
    assert candidates(roster, 'recommended_or_max_star', ()) is None
    assert not roster.match(ui.已选式神)


def test_modern_delegation_preview_replay_rejects_unidentified_roster(native, fake_clock, tmp_path):
    defaults = Settings()
    settings = replace(defaults, delegation=replace(defaults.delegation, dispatch_missions=True,
                       priorities=('捡到的宝石',), max_stamina_per_mission=200))
    steps = [
        Step(EXPLORE, click_in=(422, 620, 98, 91)),
        Step(LIST, click_in=(1119, 130, 118, 42)),
        Step(DELEGATION / 'capture-wave4-delegation-story.png', click_in=(651, 507, 105, 57)),
        Step(DELEGATION / 'capture-wave4-delegation-detail.png', click_in=(984, 299, 149, 61)),
        Step(DELEGATION / 'capture-wave4-delegation-candidates.png',
             click_in=(25, 9, 64, 66), forbid=((1090, 517, 159, 198),)),
        Step(LIST, click_in=(25, 9, 64, 66)),
        Step(EXPLORE, click_in=(15, 4, 64, 70)),
        Step(LIVE / 'viewport_recovery/capture-viewport-night.png', advance='hold'),
    ]
    device = ReplayDevice(native, steps, clock=fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['delegation']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.finished
    assert handler.result.status is Status.SKIPPED
    assert handler.result.details['skipped'] == ['捡到的宝石']
    assert handler.result.details['stamina_spent'] == 0
    assert [action.frame for action in device.actions if action.advanced] == list(range(7))
