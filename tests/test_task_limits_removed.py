"""Removed budgets must not return through old profiles, live-check or task loops."""
from dataclasses import asdict, replace

import pytest
from maaplus import App, CONTINUE, ExecutionContext, TaskFailedError, Tick

from tests.fakes import FakeDevice, Frame, evidence
from tests.safe_config import SAFE_CONFIG
from yys.console.config_store import prepare_task_settings
from yys.settings import Settings, load
from yys.tasks import find_task


def test_all_retired_settings_are_ignored_in_old_profiles(tmp_path):
    path = tmp_path / 'old.toml'
    sections = {
        'personal': 'max_attacks=1', 'guild': 'max_attacks=1',
        'team': 'max_attacks=1', 'ultra': 'max_attacks=1',
        'qiling': 'max_attacks=1\nmax_searches=0',
        'bounty': 'max_battles=1',
        'exploration': 'max_battles=1\nmax_entries=1',
        'shop': 'read_only=true', 'weekly_shop': 'read_only=true',
        'foster': 'read_only=true',
    }
    path.write_text('\n'.join(f'[{key}]\n{values}' for key, values in sections.items()), encoding='utf-8')
    settings = load(path)
    retired = {'max_attacks', 'max_battles', 'max_entries', 'max_searches', 'read_only'}
    for values in asdict(settings).values():
        if isinstance(values, dict):
            assert not retired.intersection(values)
    assert not settings.explicit_keys


@pytest.mark.parametrize('key', ['personal', 'guild', 'bounty', 'team', 'qiling', 'ultra', 'scroll'])
@pytest.mark.parametrize('safe_mode', [False, True])
def test_large_targets_survive_console_preparation(key, safe_mode):
    original = load(SAFE_CONFIG)
    settings, overrides = prepare_task_settings(original, find_task(key), 30, safe_mode=safe_mode)
    if key == 'scroll':
        assert settings.scroll.times == 30
        assert settings.personal.times == original.scroll.personal_times
        assert settings.guild.times == original.guild.times
    elif key == 'bounty':
        assert settings.bounty.times == 30
    else:
        assert overrides[key]['times'] == 30


@pytest.mark.parametrize('key', ['personal', 'guild'])
def test_raid_keeps_attacking_past_old_caps_until_target_wins(key, fake_clock):
    from .fakes import guild_card_row
    from yys.handlers.guild import GuildHandler
    from yys.handlers.personal import PersonalHandler
    from yys.handlers.raid import RaidRun
    from yys.handlers.raid import Phase
    page = (evidence(('个人突破', '达摩'), ('进入突破界面', '个人突破'), ('个人突破', '阵容上锁'))
            if key == 'personal' else evidence(('进入突破界面', '寮突一'), ('寮突', '寮突一'), ('寮突', '寮突上锁')) | guild_card_row())
    device = FakeDevice([Frame('board', page)], 'board', fake_clock)
    handler_type = PersonalHandler if key == 'personal' else GuildHandler
    handler = handler_type(find_task(key), replace(getattr(Settings(), key), times=30))
    run = RaidRun(attacks=10000, completed=29)
    handler._board(Tick(device, device.screenshot(), ExecutionContext('raid')), run)
    assert run.phase is Phase.SELECT
    assert device.actions
    run.completed = 30
    handler._board(Tick(device, device.screenshot(), ExecutionContext('raid')), run)
    assert run.phase is Phase.FINISHED
    assert run.reason == 'requested victories reached'


@pytest.mark.parametrize('kind', ['fragment', 'secret'])
def test_bounty_repeats_same_target_past_old_per_target_and_session_caps(kind, fake_clock, monkeypatch):
    from yys.handlers.bounty import BountyCard
    from yys.handlers.bounty import BountyHandler
    from yys.steps import Outcome

    def navigate(*args, **kwargs):
        yield CONTINUE

    def fight(*args, **kwargs):
        yield CONTINUE
        return Outcome.SUCCESS

    monkeypatch.setattr('yys.handlers.bounty.navigate', navigate)
    monkeypatch.setattr('yys.handlers.bounty.fight', fight)
    monkeypatch.setattr('yys.handlers.bounty.cards', lambda tick: [BountyCard(300, (200, 200, 80, 120))])
    monkeypatch.setattr('yys.handlers.bounty.destination', lambda tick: (kind, (10, 20, 30, 40)))
    device = FakeDevice([Frame('panel', evidence(('悬赏封印', '发现地点')))], 'panel', fake_clock)
    with App.from_runtime(device) as app:
        handler = BountyHandler(replace(Settings().bounty, times=8), None)
        app.task('bounty', handler).submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.last_run.completed == handler.last_run.attacks == 8


def test_old_daily_read_only_result_does_not_skip_actual_gift_claim(fake_clock, tmp_path):
    from yys.handlers.daily import DailyQueue
    from yys.handlers.shop import GiftHandler
    from yys.navigation import create_navigator
    from yys.persistence import Journal

    settings = Settings()
    config = replace(settings.daily, order=('shop',), shop=True)
    journal = Journal('daily', tmp_path)
    journal.write({'day': '2026-11-16', 'order': ['shop'], 'current': None,
                   'results': {'shop': {'status': 'read_only', 'reason': 'login gift inspected'}}})
    frames = [Frame('gift', evidence(('shop_gifts', '免费礼包')), 'loading'),
              Frame('loading', after_captures=(2, 'reward')),
              Frame('reward', evidence(('reward_dialog', '商店购买_获得奖励')), 'back'),
              Frame('back', evidence(('商店购买', '礼包屋'), ('商店购买', '返回庭院')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'gift', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = GiftHandler(settings.shop, app.navigator)
        task = app.task('shop', handler)
        state = DailyQueue(config, journal).run(app, {'shop': (task, handler)}, interval=0, day='2026-11-16')
        assert state['results']['shop']['status'] == 'completed'
        assert handler.result.details['claimed'] is True
        assert [name for name, _ in device.actions] == ['gift', 'reward', 'back']
        actions = device.actions.copy()
        DailyQueue(config, journal).run(app, {'shop': (task, handler)}, interval=0, day='2026-11-16')
        assert device.actions == actions


def test_free_gift_without_reward_stops_with_unknown_result(fake_clock):
    from yys.handlers.shop import GiftHandler
    from yys.navigation import create_navigator

    settings = Settings()
    handler = GiftHandler(replace(settings.shop, wait_timeout_ms=5000), create_navigator(settings))
    device = FakeDevice([Frame('gift', evidence(('shop_gifts', '免费礼包')))], 'gift', fake_clock)
    with App.from_runtime(device) as app:
        app.task('shop', handler).submit()
        with pytest.raises(TaskFailedError, match='领取结果未知'):
            app.run(interval=0, raise_on_failure=True)
    assert handler.completed == 0
    assert handler.last_run.claimed is None
    assert len(device.actions) == 1


def test_gift_tab_must_open_before_reporting_no_free_gift(fake_clock):
    from yys.handlers.shop import GiftHandler
    from yys.navigation import Scene, create_navigator
    from yys.ui import locator

    settings = Settings()
    shelf = evidence(('shop_gifts', '礼包屋'), ('shop_gifts', '首格每日礼包'), ('shop_gifts', '首格魂玉标价'))
    shelf[id(locator('商店购买', '返回庭院'))] = home_icon = (94, 25, 36, 21)
    frames = [Frame('event', evidence(('shop_gifts', '礼包屋'), ('shop_gifts', '商店日常')), 'loading'),
              Frame('loading', after_captures=(2, 'paid_shelf')),
              Frame('paid_shelf', shelf, 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'event', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = GiftHandler(settings.shop, app.navigator)
        app.task('shop', handler, context=Scene.SHOP_GIFT).submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.result.details['claimed'] is False
    assert [frame for frame, _ in device.actions] == ['event', 'paid_shelf']
    assert device.actions[-1][1] == home_icon


@pytest.mark.parametrize('case', ['open', 'scroll', 'retry'])
def test_daily_gift_acts_on_a_steady_tab_and_paces_a_reclick(fake_clock, case):
    from yys.handlers.shop import GiftHandler
    from yys.navigation import Scene, create_navigator
    from yys.ui import locator

    settings = Settings()
    shop = evidence(('shop_gifts', '礼包屋'))
    tab = id(locator('shop_gifts', '商店日常'))
    daily = {**shop, tab: (1186, 392, 44, 69)}
    shelf = shop | evidence(('shop_gifts', '首格每日礼包'), ('shop_gifts', '首格魂玉标价'),
                             ('商店购买', '返回庭院'))
    device = FakeDevice([
        Frame('store', shop, 'gift-house' if case == 'scroll' else 'daily'),
        Frame('gift-house', shop, 'moving'),
        Frame('moving', {**shop, tab: (1186, 535, 44, 69)}, after_captures=(1, 'daily')),
        Frame('daily', daily, 'still-daily' if case == 'retry' else 'shelf'),
        Frame('still-daily', daily, 'shelf'),
        Frame('shelf', shelf, 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ], 'store', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = GiftHandler(settings.shop, app.navigator)
        app.task('shop', handler, context=Scene.SHOP_GIFT).submit()
        app.run(interval=0, raise_on_failure=True)

    actions = dict(zip((name for name, _ in device.actions), sorted(device.acted)))
    assert handler.result.details['claimed'] is False
    assert actions['daily'] - actions['gift-house' if case == 'scroll' else 'store'] == (3 if case == 'scroll' else 2)
    assert 'moving' not in actions
    if case == 'retry':
        assert actions['still-daily'] - actions['daily'] >= 3
    assert list(actions)[-1] == 'shelf'


def test_quick_action_accepts_target_above_old_form_limit():
    from yys.console.ui_config import validate_and_normalize_ui_config
    result = validate_and_normalize_ui_config({'quick_actions': [
        {'task_key': 'personal', 'default_count': 10000},
    ]})
    assert result['quick_actions'][0]['default_count'] == 10000
