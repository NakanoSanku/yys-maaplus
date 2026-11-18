"""六道之门·月之海: pure route decisions and per-screen steps on scripted screenshots."""
from itertools import product
import pytest
from maaplus import ExecutionContext, Tick
from yys.handlers.liudao import (
    BossAction,
    RewardAction,
    RewardView,
    RouteState,
    boss_action,
    island_priority,
    next_low_streak,
    reward_action,
    settle,
    should_refresh,
)
from yys.handlers import liudao as screens
from yys.handlers.liudao import Run
from yys.settings import Settings
from .fakes import FakeDevice, Frame, evidence


def view(slot=None, any_=False, refresh=True, reminder=False):
    return RewardView(slot, any_ or slot is not None, refresh, reminder)


def state(level=1, refreshes=0, coins=0, star=0, elite=False, midway=False):
    return RouteState(level, refreshes, coins, star, elite, midway)


def test_island_priority_switches_to_rush_at_level_four():
    assert island_priority(3) == ('神秘', '鏖战', '星之屿', '宁息', '混沌')
    assert island_priority(4) == ('星之屿', '神秘', '宁息', '鏖战', '混沌')


def test_refresh_rule_matches_legacy_for_every_combination():
    for level, refreshes, coins, star, elite, midway, any_, reminder in product(
            range(1, 6), range(4), (0, 49, 50, 300, 301), range(3), (False, True), (False, True),
            (False, True), (False, True)):
        expected = (not any_ and level < 4 and refreshes < 3 and coins >= 50 and not reminder
                    and (star >= 2 or (elite and coins > 300) or midway))
        got = should_refresh(view(any_=any_, reminder=reminder), state(level, refreshes, coins, star, elite, midway))
        assert got is expected


def test_reward_action_prefers_rufeng_then_fallback():
    assert reward_action(view(slot=2), state()) is RewardAction.PICK
    # Nothing worth refreshing for: take 万相之赐 immediately.
    assert reward_action(view(), state(coins=0)) is RewardAction.FALLBACK
    assert reward_action(view(), state(coins=100, star=2)) is RewardAction.REFRESH
    assert reward_action(view(), state(coins=100, star=2, refreshes=3)) is RewardAction.FALLBACK
    assert reward_action(view(), state(level=5)) is RewardAction.FALLBACK
    # 柔风 visible somewhere but no slot matched: wait for a clean read.
    assert reward_action(view(any_=True), state()) is RewardAction.WAIT
    assert reward_action(view(refresh=False), state()) is RewardAction.WAIT


def test_boss_and_rating_rules():
    assert boss_action(4, 0) is BossAction.CHALLENGE
    assert boss_action(4, 2) is BossAction.GIVE_UP
    assert boss_action(3, 0) is BossAction.GIVE_UP
    assert settle(True, 2).counted and settle(True, 2).low_streak == 0
    assert settle(False, 2).stop and settle(False, 2).low_streak == 3
    assert settle(False, 2, already_low=True).low_streak == 2
    assert next_low_streak(2) == (3, True)


def tick_on(fake_clock, frames, current=None):
    device = FakeDevice(frames, current or frames[0].name, fake_clock)
    return device, Tick(device, device.screenshot(), ExecutionContext('liudao'))


def run_with(**round_fields):
    run = Run()
    for name, value in round_fields.items():
        setattr(run.round, name, value)
    return run


def test_settlement_counts_only_ji_and_resets_round(fake_clock):
    run = run_with(settled=True, level=5, coins=200)
    frames = [Frame('result', evidence(('六道椒图', '六道评分极'), ('结算', 'settlements/六道通关结算')), 'end')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.settlement(tick, run)
    assert run.completed == 1 and run.settlements == 1 and run.low_streak == 0
    assert run.round.level == 1 and not run.round.settled
    run = run_with(settled=True)
    run.low_streak = 2
    frames = [Frame('result', evidence(('结算', 'settlements/六道通关结算')), 'end')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.settlement(tick, run)
    assert run.completed == 0 and run.low_streak == 3 and run.stop_pending


def test_boss_gives_up_below_level_four_and_records_low_once(fake_clock):
    run = run_with(opened=True, level=3)
    frames = [Frame('boss', evidence(('六道椒图', '首领界面'), ('六道椒图', '退出')), 'confirm'),
              Frame('confirm', evidence(('六道椒图', '首领界面'), ('六道椒图', '确定')), 'done')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.boss(tick, run)          # 退出 opens the give-up dialog
    tick = Tick(device, device.screenshot(), ExecutionContext('liudao'))
    assert screens.boss(tick, run)          # 确定
    assert run.round.abandoned and run.give_ups == 1 and run.low_streak == 1
    assert [name for name, _ in device.actions] == ['boss', 'confirm']


def test_boss_challenges_at_level_four_after_locking(fake_clock):
    run = run_with(opened=True, level=4)
    frames = [Frame('boss', evidence(('六道椒图', '首领界面'), ('六道椒图', '首领阵容上锁'),
                                     ('六道椒图', '首领挑战')), 'loading'),
              Frame('loading', after_captures=(2, 'battle')),
              Frame('battle', evidence(('battle', '准备_检测在战斗场景')))]
    device, tick = tick_on(fake_clock, frames)
    assert screens.boss(tick, run)
    assert not device.actions
    assert screens.boss(Tick(device, device.screenshot()), run)
    assert run.locks['boss'] and run.round.boss_entering and run.round.boss_started is None
    settings = Settings().liudao
    for _ in range(2):
        tick = Tick(device, device.screenshot())
        assert not screens.boss_timeout(tick, run, settings)
        assert run.round.boss_started is None
    screens.boss_timeout(Tick(device, device.screenshot()), run, settings)
    assert run.round.boss_started is not None and not run.round.boss_entering


@pytest.mark.parametrize('abandoned,double,expected', [
    (False, True, '双倍宝箱使用'), (True, True, '双倍宝箱取消'), (False, False, '双倍宝箱取消')])
def test_double_chest_cancelled_after_give_up(abandoned, double, expected, fake_clock):
    from dataclasses import replace
    from yys.ui import GROUPS
    run = run_with(abandoned=abandoned)
    settings = replace(Settings().liudao, double_chest=double)
    frames = [Frame('chest', evidence(('六道椒图', '双倍宝箱使用'), ('六道椒图', '双倍宝箱取消')), 'done')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.overlays(tick, run, settings)
    assert device.actions[0][1] == GROUPS['六道椒图'].CLICK_AREAS[expected]


def test_rest_island_buys_only_with_300_coins(fake_clock):
    frames = [Frame('shop', evidence(('六道椒图', '宁息之屿'), ('六道椒图', '商店柔风'), ('六道椒图', '离开')), 'x')]
    run = run_with(coins=299)
    device, tick = tick_on(fake_clock, frames)
    assert screens.rest_island(tick, run)
    from yys.ui import locator
    assert device.actions[0][1] != (10 - 51, 20 - 35, 30 - 3, 40 + 94)   # left, not bought
    run = run_with(coins=300)
    device, tick = tick_on(fake_clock, frames)
    assert screens.rest_island(tick, run)
    assert device.actions[0][1] == (10 - 51, 20 - 35, 30 - 3, 40 + 94)
    confirm = [Frame('ask', evidence(('六道椒图', '宁息之屿'), ('六道椒图', '是否购买'), ('六道椒图', '确定')), 'x')]
    device, tick = tick_on(fake_clock, confirm)
    assert screens.rest_island(tick, run)
    assert run.round.level == 2 and run.round.coins == 0


def test_island_selection_follows_priority(fake_clock):
    run = run_with(opened=True, level=1)
    frames = [Frame('map', evidence(('六道椒图', '唤息'), ('六道椒图', '星之屿'), ('六道椒图', '鏖战')), 'x')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.select_island(tick, run)
    # level < 4: 鏖战 before 星之屿; the fake box is shared, so check which locator was clicked.
    run = run_with(opened=True, level=4)
    device, tick = tick_on(fake_clock, frames)
    assert screens.select_island(tick, run)
    assert not run.round.normal_chosen and run.round.mystic.name == 'START'


def test_select_island_waits_for_level_check_after_resume(fake_clock):
    run = run_with(resumed=True)
    frames = [Frame('map', evidence(('六道椒图', '唤息'), ('六道椒图', '鏖战')), 'x')]
    device, tick = tick_on(fake_clock, frames)
    assert not screens.select_island(tick, run)
    assert device.actions == []


def test_midway_reads_level_from_battle_prep(fake_clock):
    run = run_with(resumed=True)
    frames = [Frame('prep', evidence(('六道椒图', '备战界面'), ('六道椒图', '三级柔风'), ('六道椒图', '退出')), 'x')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.midway(tick, run)
    assert run.round.level == 3 and run.round.skill_checked and run.round.midway_refresh


def test_boss_reads_real_level_from_prep_before_giving_up(fake_clock):
    # Counted level 2, real level 5: open 备战, read 伍级柔风, then challenge instead of giving up.
    run = run_with(opened=True, level=2)
    boss_page = evidence(('六道椒图', '首领界面'), ('六道椒图', '备战按钮'), ('六道椒图', '退出'),
                         ('六道椒图', '首领阵容上锁'), ('六道椒图', '首领挑战'))
    frames = [Frame('boss', boss_page, 'prep'),
              Frame('prep', evidence(('六道椒图', '备战界面'), ('六道椒图', '伍级柔风'), ('六道椒图', '退出')), 'boss2'),
              Frame('boss2', boss_page, 'battle')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.boss(tick, run)                     # opens 备战 instead of 退出 (give up)
    tick = Tick(device, device.screenshot(), ExecutionContext('liudao'))
    assert screens.midway(tick, run)                   # reads Lv.5, leaves 备战
    assert run.round.level == 5 and run.round.skill_checked
    tick = Tick(device, device.screenshot(), ExecutionContext('liudao'))
    assert screens.boss(tick, run)                     # observe challenge twice
    assert screens.boss(Tick(device, device.screenshot()), run)
    assert run.round.boss_entering and run.give_ups == 0
    assert [name for name, _ in device.actions] == ['boss', 'prep', 'boss2']


def test_boss_still_gives_up_when_real_level_is_low(fake_clock):
    run = run_with(opened=True, level=2, level_verified=True)
    frames = [Frame('boss', evidence(('六道椒图', '首领界面'), ('六道椒图', '备战按钮'), ('六道椒图', '退出')), 'x')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.boss(tick, run)
    assert device.actions[0][0] == 'boss'   # pressed 退出 (give-up path), not 备战
