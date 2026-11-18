"""Removed budgets must not return through old profiles, live-check or task loops."""
from dataclasses import asdict, replace

import pytest
from maaplus import App, CONTINUE, ExecutionContext, Tick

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
    from yys.handlers.raid import RaidHandler
    from yys.handlers.raid import RaidRun
    from yys.handlers.raid import Phase
    page = (evidence(('个人突破', '达摩'), ('进入突破界面', '个人突破'), ('个人突破', '阵容上锁'))
            if key == 'personal' else evidence(('进入突破界面', '寮突一'), ('寮突', '寮突一'), ('寮突', '寮突上锁')))
    device = FakeDevice([Frame('board', page)], 'board', fake_clock)
    handler = RaidHandler(find_task(key), replace(getattr(Settings(), key), times=30))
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
    from yys.daily import DailyQueue
    from yys.handlers.shop import GiftHandler
    from yys.navigation import create_navigator
    from yys.persistence import Journal

    settings = Settings()
    config = replace(settings.daily, order=('shop',), shop=True)
    journal = Journal('daily', tmp_path)
    journal.write({'day': '2026-11-16', 'order': ['shop'], 'current': None,
                   'results': {'shop': {'status': 'read_only', 'reason': 'login gift inspected'}}})
    frames = [Frame('gift', evidence(('shop_gifts', '免费礼包')), 'reward'),
              Frame('reward', evidence(('reward_dialog', '商店购买_获得奖励')), 'daily'),
              Frame('daily', evidence(('shop_gifts', '每日礼包')), 'back'),
              Frame('back', evidence(('商店购买', '商店日常'), ('商店购买', '返回庭院')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'gift', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = GiftHandler(settings.shop, app.navigator)
        task = app.task('shop', handler)
        state = DailyQueue(config, journal).run(app, {'shop': (task, handler)}, interval=0, day='2026-11-16')
        assert state['results']['shop']['status'] == 'completed'
        assert [name for name, _ in device.actions] == ['gift', 'reward', 'daily', 'back']
        actions = device.actions.copy()
        DailyQueue(config, journal).run(app, {'shop': (task, handler)}, interval=0, day='2026-11-16')
        assert device.actions == actions


def test_quick_action_accepts_target_above_old_form_limit():
    from yys.console.ui_config import validate_and_normalize_ui_config
    result = validate_and_normalize_ui_config({'quick_actions': [
        {'task_key': 'personal', 'default_count': 10000},
    ]})
    assert result['quick_actions'][0]['default_count'] == 10000
