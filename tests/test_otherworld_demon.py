from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path

from maaplus import App, Tick
import pytest

from yys.console import plans
from yys.console.daily_goals import GOAL_TASKS, WINDOWS
from yys.console.models import QueueItem
from yys.console.roi import aggregate_roi
from yys.console.task_info import task_catalog
from yys.diagnostics import image_runtime
from yys.handlers.common import Status
from yys.handlers.otherworld_demon import OtherworldDemonHandler, Quote, protection_reason, read_quote
from yys.navigation import Scene, create_navigator
from yys.pending_journals import list_pending, resolve_pending
from yys.persistence import Journal, device_state_root
from yys.settings import Settings
from yys.settings.daily import OtherworldDemonSettings
from yys.tasks import find_task, register_tasks, validate_task_options, validate_task_run
from yys.telemetry import CHINA, game_day
from yys.ui import locator
from yys.ui.screens.demon_encounter.otherworld_demon import OtherworldDemonUI as UI, cost_after_icon, overlay_control, team_lock

from .fakes import FakeDevice, Frame, evidence
from .replay import ReplayDevice, Step, load_frame, match_box


LIVE = Path('tests/fixtures/live')
FIXTURES = LIVE / 'otherworld_demon'
HOME = LIVE / 'viewport_recovery/capture-viewport-night.png'
TOWN = LIVE / 'town/capture-wave4-town-sakura.png'
ID = 'otherworld_demon'
QUOTE = Quote('普通', 30, 0, 500)
ICON = (1157, 677, 20, 15)


def capture(name):
    return FIXTURES / f'capture-wave4-otherworld-{name}.png'


@pytest.mark.native
def test_live_lobby_and_overlays_are_distinct_from_the_present_map():
    with image_runtime(compact=True) as native:
        nav = create_navigator(Settings())
        hub = Tick(native, load_frame(capture('hub-night')))
        assert nav.detect(hub) is Scene.DEMON_HUB
        assert hub.match(locator('demon_encounter', '彼世入口'))
        present = Tick(native, load_frame(LIVE / 'demon_encounter/capture-demon-present-map.png'))
        assert nav.detect(present) is Scene.DEMON_ENCOUNTER and read_quote(present) is None
        locked = Tick(native, load_frame(capture('lobby')))
        assert nav.detect(locked) is Scene.OTHERWORLD_DEMON
        assert locked.match(locator('单人挑战', '挑战_彼世'))
        assert not nav._has_scene_marker(Scene.SOLO, locked)
        assert not find_task('solo').on_page(locked)
        assert locked.match(UI.挑战).box == (1152, 621, 61, 29)
        assert locked.match(UI.队伍预设).box == (633, 678, 71, 19)
        assert team_lock(locked) is None
        assert read_quote(locked) == Quote(weekly_bonus=60)
        for name, control in (('first', '公告关闭'), ('rules', '规则关闭'), ('bonus', '加成说明')):
            tick = Tick(native, load_frame(capture(name)))
            assert nav.detect(tick) is Scene.OTHERWORLD_DEMON
            assert overlay_control(tick) == control and read_quote(tick) is None


@pytest.mark.native
def test_real_night_lobby_replay_skips_locked_challenge_and_goes_home(fake_clock, tmp_path):
    with image_runtime(compact=True) as native:
        hub, first, lobby = (capture(name) for name in ('hub-night', 'first', 'lobby'))
        frames = [
            Step(TOWN, click_in=match_box(native, TOWN, 'demon_encounter', '町中入口')),
            Step(hub, click_in=match_box(native, hub, 'demon_encounter', '彼世入口')),
            Step(first, click_in=match_box(native, first, ID, '公告关闭')),
            Step(lobby, click_in=match_box(native, lobby, ID, '返回'), forbid=((950, 546, 325, 174),)),
            Step(hub, click_in=(10, 3, 69, 63)),
            Step(TOWN, click_in=match_box(native, TOWN, 'town', '庭院路标')),
            Step(HOME, advance='hold'),
        ]
        device = ReplayDevice(native, frames, clock=fake_clock)
        settings = replace(Settings(), otherworld_demon=OtherworldDemonSettings(enabled=True))
        journal = Journal(ID, tmp_path)
        with App.from_runtime(device, navigator=create_navigator(settings)) as app:
            handle, handler = register_tasks(app, settings)[ID]
            handler.journal = journal
            handle.submit()
            app.run(interval=0, raise_on_failure=True)
        assert device.finished and [action.frame for action in device.actions] == list(range(6))
        assert handler.result.status is Status.SKIPPED
        assert handler.result.details['stamina_spent'] == 0
        assert handler.result.details['weekly_bonus_remaining'] == 60 and journal.read() == {}


def modern_lobby():
    return {
        **evidence((ID, '标题'), (ID, '返回'), (ID, '挑战')),
        id(UI.标题): (157, 23, 121, 17),
        id(UI.返回): (24, 18, 35, 38),
        id(UI.挑战): (1152, 621, 61, 29),
        id(UI.阵容上锁): (740, 612, 39, 46),
        id(UI.当前难度): {'box': (1140, 514, 73, 35), 'text': '普通'},
        id(UI.本周奖励加成): {'box': (52, 603, 233, 29), 'text': '本周挑战奖励加成0/60'},
        id(UI.挑战体力图标): ICON,
        id(cost_after_icon(ICON)): {'box': (1182, 676, 27, 16), 'text': '×30'},
    }


def exit_frames(lobby):
    return [
        Frame('return', lobby, 'hub'),
        Frame('hub', evidence(('demon_encounter', '大厅标题'), ('demon_encounter', '现世入口'),
                              ('demon_encounter', '彼世入口'), ('demon_encounter', '返回')), 'town'),
        Frame('town', evidence(('town', '庭院路标'), ('town', '秘卷书童')), 'home'),
        Frame('home', evidence(('courtyard', '庭院灯笼_加成'))),
    ]


def run_case(frames, fake_clock, journal, config, *, initial='lobby', budget=None):
    device = FakeDevice(frames, initial, fake_clock)
    navigator = create_navigator(Settings())
    handler = OtherworldDemonHandler(config, navigator, journal)
    handler.budget_stamina_limit = budget
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('彼世逢魔', handler, timeout=60_000, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.current == 'home'
    return handler.result, device.actions


def test_zero_daily_challenges_and_pending_submission_skip_before_entering(fake_clock, tmp_path):
    journal = Journal(ID, tmp_path)
    today = game_day().isoformat()
    cfg = OtherworldDemonSettings(enabled=True)
    yesterday = (game_day() - timedelta(days=1)).isoformat()
    for day, attempted, pending in ((today, 1, False), (today, 0, True), (yesterday, 0, True)):
        journal.write({'day': day, 'attempted': attempted, 'pending': pending})
        result, inputs = run_case(exit_frames(modern_lobby()), fake_clock, journal, cfg, initial='home')
        assert result.status is Status.SKIPPED and not inputs
        assert result.details['remaining'] == 1 - attempted


@pytest.mark.parametrize('settlement_key, status, wins, defeats', [
    ('通用胜利结算', Status.COMPLETED, 1, 0), ('失败结算通用', Status.FAILED, 0, 1),
])
@pytest.mark.parametrize('battle_frame', [True, False])
def test_settlement_updates_stamina_cap_and_roi(fake_clock, tmp_path, monkeypatch,
                                               settlement_key, status, wins, defeats, battle_frame):
    monkeypatch.setattr('yys.handlers.otherworld_demon.sample', lambda tick: {'体力': (500, 1)})
    journal = Journal(ID, tmp_path)
    lobby = modern_lobby()
    frames = [
        Frame('lobby', lobby, 'battle' if battle_frame else 'result'),
        Frame('result', evidence(('结算', 'settlements/' + settlement_key)), 'return'),
        *exit_frames(lobby),
    ]
    if battle_frame:
        frames.insert(1, Frame('battle', evidence(('battle', '准备_检测在战斗场景')), after_captures=(1, 'result')))
    result, inputs = run_case(frames, fake_clock, journal, OtherworldDemonSettings(enabled=True, times=2), budget=35)
    assert [name for name, _ in inputs] == ['lobby', 'result', 'return', 'hub', 'town']
    assert journal.read() == {'day': game_day().isoformat(), 'attempted': 1}
    assert result.status is status
    assert result.details == {'completed': wins, 'wins': wins, 'defeats': defeats, 'stamina_spent': 30,
                              'stamina_unconfirmed': 0, 'remaining': 0, 'weekly_bonus_remaining': 0}
    stamp = datetime(2026, 12, 10, 12, tzinfo=CHINA)
    record = {'task': ID, 'finished_at': stamp.isoformat(), 'status': 'done' if wins else 'failed', 'result': result.json()}
    row, = aggregate_roi([record], days=1, now=stamp)['dungeons']
    assert (row['name'], row['rounds'], row['wins'], row['defeats'], row['stamina']) == ('彼世逢魔', 1, wins, defeats, 30)


def test_unconfirmed_battle_recovers_without_retrying_or_reusing_budget(fake_clock, tmp_path, monkeypatch):
    monkeypatch.setattr('yys.handlers.otherworld_demon.sample', lambda tick: {'体力': (500, 1)})
    journal = Journal(ID, tmp_path)
    lobby = modern_lobby()
    cfg = OtherworldDemonSettings(enabled=True, times=2, wait_timeout_ms=6_000)
    result, inputs = run_case([Frame('lobby', lobby, 'return'), *exit_frames(lobby)],
                              fake_clock, journal, cfg, budget=50)
    assert result.status is Status.FAILED and [name for name, _ in inputs] == ['lobby', 'return', 'hub', 'town']
    assert journal.read()['pending'] is True
    assert result.details['stamina_unconfirmed'] == 30 and result.details['stamina_spent'] == 0
    plan = {'budget_reserved': 50, 'max_stamina_budget': 50, 'items': [{'task': ID}]}
    item = QueueItem('failed', ID, '彼世逢魔', plan_index=0, budget_stamina_limit=50, status='failed')
    plans.settle_budget(plan, item, result.details)
    assert plan['budget_reserved'] == 30


def test_verified_first_battle_survives_a_second_round_lock_mismatch(fake_clock, tmp_path, monkeypatch):
    monkeypatch.setattr('yys.handlers.otherworld_demon.sample', lambda tick: {'体力': (500, 1)})
    journal = Journal(ID, tmp_path)
    lobby = modern_lobby()
    second = {**lobby, id(UI.阵容上锁): (640, 642, 39, 46)}
    frames = [Frame('lobby', lobby, 'result'),
              Frame('result', evidence(('结算', 'settlements/通用胜利结算')), 'return'),
              *exit_frames(second)]
    cfg = OtherworldDemonSettings(enabled=True, times=2, max_daily_challenges=2, wait_timeout_ms=3000)
    result, inputs = run_case(frames, fake_clock, journal, cfg)
    assert result.status is Status.COMPLETED and result.details['completed'] == 1
    assert journal.read() == {'day': game_day().isoformat(), 'attempted': 1}
    assert [frame for frame, _ in inputs] == ['lobby', 'result', 'return', 'hub', 'town']


def test_can_configure_the_all_day_task_and_reject_unverified_resources():
    settings = Settings()
    with pytest.raises(ValueError, match='enabled'):
        validate_task_run(settings, ID, 1)
    assert ID not in GOAL_TASKS and ID not in WINDOWS
    catalog, = [task for task in task_catalog() if task['key'] == ID]
    assert catalog['supports_team_preset'] and not catalog['enabled_by_default']
    picks = {'team_preset': '1-2', 'lock_team': True, 'max_daily_challenges': 2, 'stamina_reserve': 100}
    assert validate_task_options(ID, picks) == picks
    assert not protection_reason(QUOTE, settings.otherworld_demon, 30)
    assert '费用' in protection_reason(Quote(weekly_bonus=60), settings.otherworld_demon)
    assert '保留量' in protection_reason(QUOTE, OtherworldDemonSettings(stamina_reserve=471))
    assert '门票' in protection_reason(QUOTE, OtherworldDemonSettings(ticket_reserve=1))
    assert '预算' in protection_reason(QUOTE, settings.otherworld_demon, 29)


@pytest.mark.parametrize('outcome,count', [('confirmed', 2), ('cleared', 1)])
def test_otherworld_pending_is_reconcilable_through_cli(outcome, count, tmp_path, capsys):
    from yys.cli import main

    root = device_state_root(tmp_path, 'offline-journal-test')
    ledger = Journal(ID, root)
    ledger.write({'day': '2026-11-15', 'attempted': 1, 'difficulty': '普通', 'stamina_cost': 30, 'pending': True})
    flags = ['--config-dir', str(tmp_path), '--device-identity', 'offline-journal-test']
    assert main(['journal', 'list', *flags]) == 0
    item, = json.loads(capsys.readouterr().out)
    assert item['journal'] == ID and item['entry'] == '2026-11-15'
    assert item['details'] == {'difficulty': '普通', 'stamina_cost': 30, 'attempted': 1}
    assert main(['journal', 'resolve', *flags, ID, item['entry'], outcome,
                 '--revision', item['revision'], '--confirm']) == 0
    assert not list_pending(root)
    assert ledger.read()['attempted'] == count
    with pytest.raises(ValueError, match='已经变化'):
        resolve_pending(root, ID, item['entry'], item['revision'], outcome, confirm=True)


def test_otherworld_network_pause_does_not_expire_settlement_before_any_battle_frame(monkeypatch):
    from types import SimpleNamespace
    from yys.steps import Outcome

    module = 'yys.handlers.otherworld_demon'
    monkeypatch.setattr(module + '.now', lambda tick: tick.at)
    monkeypatch.setattr(module + '.settlement', lambda tick, *args, **kwargs: tick.outcome)
    monkeypatch.setattr(module + '.otherworld_visible', lambda tick: tick.lobby)
    monkeypatch.setattr(module + '.overlay_control', lambda tick: None)
    cfg = OtherworldDemonSettings(enabled=True, wait_timeout_ms=3000)
    handler = OtherworldDemonHandler(cfg, None)
    tick = SimpleNamespace(state={}, at=0, outcome=Outcome.NONE, lobby=True)
    sequence = handler.battle(SimpleNamespace(tick=tick))
    next(sequence)
    tick.state['network_resumed_from'] = 1000
    tick.at, tick.outcome, tick.lobby = 20_000, Outcome.SUCCESS, False
    next(sequence)
    tick.at = 20_100
    next(sequence)
    tick.at, tick.outcome, tick.lobby = 20_200, Outcome.NONE, True
    next(sequence)
    with pytest.raises(StopIteration) as stopped:
        next(sequence)
    assert stopped.value.value is Outcome.SUCCESS and not tick.state
