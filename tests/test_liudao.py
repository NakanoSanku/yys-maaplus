"""六道之门·月之海: pure route decisions and per-screen steps on scripted screenshots."""
from dataclasses import replace
from itertools import product
import pytest
from maaplus import CONTINUE, DONE, YIELD, ExecutionContext, Tick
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
from yys.handlers.liudao_jue import JueHandler, JueRun
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import LIUDAO, find_task
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence


@pytest.mark.parametrize('task', ('liudao', 'liudao_jue'))
def test_six_paths_soul_pair_is_validated_and_reaches_device_defaults(task):
    from yys.console.config_store import task_form_values
    from yys.tasks import task_run_settings

    original = Settings()
    settings, _ = task_run_settings(original, task, 1, options={'team_preset': ['7-1', '7-2']})
    config = getattr(settings, task)
    assert config.preset_enabled and config.preset == ('7-1', '7-2')
    assert task_form_values(task, config)['team_preset'] == ('7-1', '7-2')
    disabled, _ = task_run_settings(settings, task, 1, options={'team_preset': False})
    assert task_form_values(task, getattr(disabled, task))['team_preset'] is False
    for invalid in ('7-1', ['7-1'], ['7-1', '7-1'], ['六道/椒图', '【六道】/【椒图】']):
        with pytest.raises(ValueError, match='两套御魂方案'):
            task_run_settings(original, task, 1, options={'team_preset': invalid})


@pytest.mark.parametrize('task', ('liudao', 'liudao_jue'))
@pytest.mark.parametrize('first_requires_confirmation', (False, True))
def test_two_gear_receipts_return_to_existing_formation_without_deploying(
        task, first_requires_confirmation, fake_clock, monkeypatch):
    from dataclasses import replace
    from yys.handlers import roster_presets
    from yys.handlers.six_paths_souls import equip_six_paths_souls
    from yys.ui.screens.liudao_jue.jue_entry import ObservedJueEntryUI

    first = (982, 150, 28, 28)
    second = (982, 301, 28, 28)

    def group(_, number):
        yield from ()
        assert number == 7
        return '六道'

    def team(_, number):
        yield from ()
        return '椒图', (first, second)[number - 1]

    monkeypatch.setattr(roster_presets, 'numbered_roster_group', group)
    monkeypatch.setattr(roster_presets, 'numbered_roster_team', team)
    formation = {id(ObservedJueEntryUI.上阵提示): (516, 29, 293, 26)} | evidence(('liudao_prepare', '编队式神录'))
    picker = evidence(('preset', '式神录队伍预设'), ('preset', '式神录返回'))
    receipt = evidence(('preset', '式神录装备御魂成功'))
    frames = [
        Frame('formation', formation, 'roster'),
        Frame('roster', evidence(('preset', '式神录预设')), 'first'),
        Frame('first', picker, 'confirm' if first_requires_confirmation else 'first-receipt'),
        Frame('confirm', evidence(('preset_confirm', '更换预设御魂'), ('preset_confirm', '更换确定')), 'first-receipt'),
        Frame('first-receipt', picker | receipt, after_captures=(2, 'second')),
        Frame('second', picker, 'second-receipt'),
        Frame('second-receipt', picker | receipt, 'restored'),
        Frame('restored', formation),
    ]
    device = FakeDevice(frames, 'formation', fake_clock)
    ctx = ExecutionContext(task)
    run = Run()
    settings = replace(getattr(Settings(), task), preset_enabled=True, preset=('7-1', '7-2'))
    group_name = '六道觉' if task == 'liudao_jue' else '六道椒图'
    for _ in range(30):
        handled = equip_six_paths_souls(Tick(device, device.screenshot(), ctx), run, settings, None, group_name)
        if not handled:
            break
    assert run.souls_ready and device.current == 'restored'
    confirm = [('confirm', (10, 20, 30, 40))] if first_requires_confirmation else []
    assert device.actions == [('formation', (10, 20, 30, 40)), ('roster', (10, 20, 30, 40)),
                              ('first', first), *confirm, ('second', second), ('second-receipt', (10, 20, 30, 40))]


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
    assert not settle(False, 2, limit=5).stop
    assert settle(False, 4, limit=5).stop
    assert settle(False, 1, already_low=True, limit=1).low_streak == 1


def tick_on(fake_clock, frames, current=None):
    device = FakeDevice(frames, current or frames[0].name, fake_clock)
    return device, Tick(device, device.screenshot(), ExecutionContext('liudao'))


def run_with(**round_fields):
    run = Run()
    for name, value in round_fields.items():
        setattr(run.round, name, value)
    return run


def handler_on(fake_clock, frames, run):
    device, tick = tick_on(fake_clock, frames)
    run.since = screens.now(tick)
    tick.state['liudao'] = run
    return screens.LiudaoHandler(LIUDAO, Settings().liudao), device, tick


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


@pytest.mark.parametrize('legacy_confirm', [False, True])
def test_boss_abandon_dialogs_cover_the_boss_until_settlement_and_return(fake_clock, legacy_confirm):
    run = run_with(opened=True, level=3, level_verified=True)
    run.low_rating_limit = 1
    menu = evidence(('六道椒图', '放弃试炼'))
    if legacy_confirm:
        confirm = evidence(('六道椒图', '放弃弹窗'), ('六道椒图', '放弃前行确认'))
    else:
        confirm = evidence(('liudao_abandon_confirm', '试炼确认标题'), ('六道椒图', '确定'))
    back = ('六道椒图', '左上角返回')
    frames = [
        Frame('boss', evidence(('六道椒图', '首领界面'), ('六道椒图', '退出')), 'menu'),
        Frame('menu', menu, 'stale-menu'),
        Frame('stale-menu', menu, after_captures=(1, 'other-confirm')),
        Frame('other-confirm', evidence(('六道椒图', '确定')), after_captures=(1, 'confirm')),
        Frame('confirm', confirm, 'stale-confirm'),
        Frame('stale-confirm', confirm, after_captures=(2, 'rewards')),
        Frame('rewards', evidence(('六道椒图', '结算获得奖励')), 'rating'),
        Frame('rating', evidence(('结算', 'settlements/六道通关结算')), 'lobby'),
        Frame('lobby', evidence(('六道椒图', '攻略'), ('liudao_entry', '月之海标题'),
                                ('liudao_entry', '六道玩法详情'), back), 'hub'),
        Frame('hub', evidence(('six_paths_selection', '六道标题'), back), 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'), ('六道椒图', '探索主界面加成'))),
    ]
    handler, device, tick = handler_on(fake_clock, frames, run)
    handler.navigator = create_navigator(Settings())
    for _ in range(16):
        if handler(tick) is DONE:
            break
        tick = Tick(device, device.screenshot(), tick.context)
    else:
        pytest.fail(f'low-level trial stopped on {device.current}; actions={device.actions}')
    assert [name for name, _ in device.actions] == ['boss', 'menu', 'confirm', 'rewards', 'rating', 'lobby', 'hub']
    assert (run.give_ups, run.low_streak, run.settlements, run.completed) == (1, 1, 1, 0)
    assert run.stop_pending and run.round.boss_abandon_button is None


def test_boss_abandon_can_retry_confirmation_without_counting_it_twice(fake_clock):
    run = run_with(opened=True, level=2, boss_abandon_button='放弃试炼')
    confirm = evidence(('liudao_abandon_confirm', '试炼确认标题'), ('六道椒图', '确定'))
    frames = [Frame('confirm', confirm)]
    device, tick = tick_on(fake_clock, frames)
    assert screens.abandon_trial(tick, run)
    assert not screens.abandon_trial(Tick(device, device.screenshot(), tick.context), run)
    fake_clock[0] += 4
    assert screens.abandon_trial(Tick(device, device.screenshot(), tick.context), run)
    assert run.round.abandoned and run.give_ups == 1 and run.low_streak == 1
    assert len(device.actions) == 2


@pytest.mark.parametrize(('limit', 'last_button'), [(3, None), (1, '确定')])
def test_boss_timeout_returning_directly_to_lobby_finishes_round(fake_clock, limit, last_button):
    run = run_with(opened=not last_button, level=4, boss_attempts=screens.MAX_BOSS_ATTEMPTS,
                   boss_abandon_button=last_button, abandoned=bool(last_button),
                   low_recorded=bool(last_button))
    run.low_rating_limit = limit
    run.low_streak = run.give_ups = int(bool(last_button))
    frames = [
        Frame('lobby', evidence(('六道椒图', '攻略'), ('六道椒图', '椒图开启')), 'start'),
        Frame('start'),
    ]
    handler, device, tick = handler_on(fake_clock, frames, run)
    assert handler(tick) is CONTINUE
    assert not device.actions
    assert (run.settlements, run.give_ups, run.low_streak) == (1, 1, 1)
    assert run.round.boss_attempts == 0 and not run.round.opened
    assert handler(Tick(device, device.screenshot(), tick.context)) is YIELD
    assert not device.actions
    assert handler(Tick(device, device.screenshot(), tick.context)) is CONTINUE
    if limit == 1:
        assert run.finishing and not device.actions
    else:
        assert run.round.opened and [name for name, _ in device.actions] == ['lobby']


@pytest.mark.parametrize('markers', [
    (('battle', '准备_检测在战斗场景'),),
    (('liudao_entry', '月之海标题'), ('六道椒图', '唤息'), ('六道椒图', '鏖战')),
    (('liudao_map', '场景加载'), ('六道椒图', '唤息'), ('六道椒图', '鏖战之屿')),
    (('六道椒图', '宁息之屿'), ('六道椒图', '是否购买'), ('六道椒图', '确定')),
    (('六道椒图', '首领界面'), ('六道椒图', '首领挑战')),
    (('六道椒图', '结算获得奖励'),),
], ids=['battle', 'island-map', 'island-loading', 'shop-dialog', 'boss', 'settlement'])
def test_moon_does_not_yield_during_a_round(fake_clock, markers):
    run = run_with(opened=True, level=4, coins=300)
    handler, _, tick = handler_on(fake_clock, [Frame('trial', evidence(*markers))], run)
    handler.navigator = create_navigator(Settings())
    assert handler(tick) is CONTINUE
    assert not run.yielded and run.settlements == 0


@pytest.mark.parametrize(('task', 'handler_type', 'run_type', 'title', 'start', 'continue_key'), [
    ('liudao', screens.LiudaoHandler, Run, ('liudao_entry', '月之海标题'), '椒图开启', '椒图继续'),
    ('liudao_jue', JueHandler, JueRun, ('jue_entry', '孔雀国标题'), '开启', '继续'),
], ids=['moon', 'peacock'])
def test_six_paths_resumes_its_clock_and_keeps_the_low_rating_stop(fake_clock, task, handler_type, run_type,
                                                               title, start, continue_key):
    settings = Settings()
    spec = find_task(task)
    config = replace(getattr(settings, task), times=3, stuck_timeout_ms=5000, low_rating_limit=2)
    handler = handler_type(spec, config, create_navigator(settings))
    lobby = evidence(title, ('liudao_entry', '六道玩法详情'), (spec.group, '攻略'))
    foreign = evidence(('进入突破界面', '寮突一'), (spec.group, '攻略'), (spec.group, start))
    exit_area = (80, 90, 25, 30)
    foreign[id(locator('退出突破界面', '退出'))] = exit_area
    frames = [Frame('loading', lobby | evidence(('liudao_map', '场景加载')), after_captures=(1, 'can-continue')),
              Frame('can-continue', lobby | evidence((spec.group, continue_key)), after_captures=(1, 'lobby')),
              Frame('lobby', lobby | evidence((spec.group, start))), Frame('guild', foreign, 'explore'),
              Frame('explore', evidence(('加成管理', '探索主界面加成'), ('explore', '六道快捷入口')), 'hub'),
              Frame('hub', evidence(('six_paths_selection', '六道标题'), ('six_paths_selection', spec.scene.value)), 'lobby')]
    device, tick = tick_on(fake_clock, frames)
    run = run_type(completed=1, settlements=2, low_streak=1, give_ups=1, souls_ready=True,
                   low_rating_limit=config.low_rating_limit)
    tick.state[task] = run
    screens.finish_rating(run, False, tick)
    assert handler(tick) is CONTINUE and not device.actions
    assert handler(Tick(device, device.screenshot(), tick.context)) is CONTINUE and not device.actions
    assert handler(Tick(device, device.screenshot(), tick.context)) is YIELD

    device.current = 'guild'
    fake_clock[0] += 10
    tick.context.excluded_seconds += 1
    resume_tick = Tick(device, device.screenshot(), tick.context)
    assert handler(resume_tick) is CONTINUE
    assert not run.yielded and run.since == screens.now(resume_tick) and not run.souls_ready
    assert device.actions == [('guild', exit_area)]
    for _ in range(8):
        assert handler(Tick(device, device.screenshot(), tick.context)) is CONTINUE
        if run.finishing:
            break
    assert run.stop_pending and run.finishing
    assert (run.completed, run.settlements, run.low_streak, run.give_ups) == (1, 3, 2, 1)
    assert [page for page, _ in device.actions] == ['guild', 'explore', 'hub']


def test_boss_challenges_at_level_four_after_locking(fake_clock):
    run = run_with(opened=True, level=4)
    frames = [Frame('boss', evidence(('六道椒图', '首领界面'), ('六道椒图', '首领阵容上锁'),
                                     ('六道椒图', '首领挑战')), 'loading'),
              Frame('loading', after_captures=(2, 'battle')),
              Frame('battle', evidence(('battle', '准备_检测在战斗场景')))]
    device, tick = tick_on(fake_clock, frames)
    assert screens.boss(tick, run)
    assert [name for name, _ in device.actions] == ['boss']
    assert run.locks['boss'] and run.round.boss_entering and run.round.boss_started is None
    settings = Settings().liudao
    for _ in range(2):
        tick = Tick(device, device.screenshot())
        assert not screens.boss_timeout(tick, run, settings)
        assert run.round.boss_started is None
    screens.boss_timeout(Tick(device, device.screenshot()), run, settings)
    assert run.round.boss_started is not None and not run.round.boss_entering


def test_boss_retries_only_on_current_challenge_page(fake_clock):
    run = run_with(opened=True, level=4)
    boss_page = evidence(('六道椒图', '首领界面'), ('六道椒图', '首领阵容上锁'), ('六道椒图', '首领挑战'))
    frames = [Frame('boss', boss_page, after_captures=(2, 'loading')),
              Frame('loading', after_captures=(1, 'retry')),
              Frame('retry', boss_page, 'done')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.boss(tick, run)
    assert not screens.boss(Tick(device, device.screenshot()), run)
    fake_clock[0] += 4
    assert not screens.boss(Tick(device, device.screenshot()), run)
    assert screens.boss(Tick(device, device.screenshot()), run)
    assert [name for name, _ in device.actions] == ['boss', 'retry']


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
    assert device.actions[0][1] != (10 - 51, 20 - 35, 30 - 3, 40 + 94)   # left, not bought
    run = run_with(coins=300)
    device, tick = tick_on(fake_clock, frames)
    assert screens.rest_island(tick, run)
    assert device.actions[0][1] == (10 - 51, 20 - 35, 30 - 3, 40 + 94)


def test_shop_waits_for_confirmation_and_leaves_even_if_item_is_still_visible(fake_clock):
    run = run_with(opened=True, coins=700)
    shop = evidence(('六道椒图', '宁息之屿'), ('六道椒图', '商店柔风'), ('六道椒图', '离开'))
    dialog = evidence(('六道椒图', '是否购买'), ('六道椒图', '确定'))
    frames = [
        Frame('offer', shop, 'opening'),
        Frame('opening', shop, after_captures=(2, 'confirm')),
        Frame('confirm', dialog, 'purchasing'),
        Frame('purchasing', shop | dialog, after_captures=(3, 'closing')),
        Frame('closing', shop | evidence(('六道椒图', '确定')), after_captures=(1, 'purchased')),
        Frame('purchased', shop, 'map'),
        Frame('map', evidence(('六道椒图', '唤息'), ('六道椒图', '宁息')), 'another-shop'),
        Frame('another-shop', shop, 'opening'),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    handler(first)
    for _ in range(7):
        handler(Tick(device, device.screenshot(), first.context))
        assert (run.round.level, run.round.coins) == (1, 700)
    handler(Tick(device, device.screenshot(), first.context))
    assert (run.round.level, run.round.coins) == (2, 400)
    assert [name for name, _ in device.actions] == ['offer', 'confirm', 'purchased']
    for _ in range(2):
        handler(Tick(device, device.screenshot(), first.context))
    assert [name for name, _ in device.actions][-2:] == ['map', 'another-shop']
    assert (run.round.level, run.round.coins) == (2, 400)


def test_island_selection_follows_priority(fake_clock):
    star = (700, 280, 30, 30)
    frames = [Frame('map', evidence(('六道椒图', '唤息'), ('六道椒图', '鏖战')) | {
        id(locator('六道椒图', '星之屿')): star,
    }, 'x')]
    for level, expected in ((1, (10, 20, 30, 40)), (4, star)):
        run = run_with(opened=True, level=level)
        device, tick = tick_on(fake_clock, frames)
        assert screens.select_island(tick, run)
        assert device.actions == [('map', expected)]


def test_island_selection_stops_recognizing_after_the_first_priority_match(fake_clock):
    mystic = (620, 330, 25, 25)
    battle = id(locator('六道椒图', '鏖战'))
    frames = [Frame('map', evidence(('六道椒图', '唤息')) | {
        id(locator('六道椒图', '神秘_图色')): mystic,
        battle: (430, 475, 16, 18),
    })]
    device, tick = tick_on(fake_clock, frames)
    assert screens.select_island(tick, run_with(opened=True))
    assert device.actions == [('map', mystic)]
    assert all(marker != battle for _, marker in device.matches)


def test_island_map_polls_until_the_first_clickable_island_and_reports_steps(fake_clock):
    from types import SimpleNamespace

    run = run_with(opened=True)
    map_hits = evidence(('六道椒图', '唤息'))
    frames = [
        Frame('labels-loading', map_hits, after_captures=(1, 'map')),
        Frame('map', map_hits | evidence(('六道椒图', '混沌')), 'done'),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    log = []
    device.trace = SimpleNamespace(write=lambda *args, **fields: log.append((args, fields)))
    handler(first)
    assert not device.actions and handler.current_phase == 'LIUDAO_SELECT_ISLAND'
    assert first.context._next_tick_delay_ms == screens.ISLAND_POLL_MS
    handler(Tick(device, device.screenshot(), first.context))
    assert [name for name, _ in device.actions] == ['map']
    assert log[0][0] == ('logic.step',) and log[0][1]['island'] == '混沌'


def test_select_island_waits_for_level_check_after_resume(fake_clock):
    run = run_with(resumed=True)
    frames = [Frame('map', evidence(('六道椒图', '唤息'), ('六道椒图', '鏖战')), 'x')]
    device, tick = tick_on(fake_clock, frames)
    assert not screens.select_island(tick, run)
    assert device.actions == []


def test_only_the_original_island_map_observes_the_reclick_delay(fake_clock):
    run = run_with(opened=True)
    frames = [
        Frame('first-map', evidence(('六道椒图', '唤息'), ('六道椒图', '宁息')), after_captures=(2, 'shop')),
        Frame('shop', evidence(('六道椒图', '宁息之屿'), ('六道椒图', '离开')), 'next-map'),
        Frame('next-map', evidence(('六道椒图', '唤息'), ('六道椒图', '鏖战')), 'done'),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    handler(first)
    original_deadline = run.round.island_next
    for _ in range(3):
        fake_clock[0] -= .25  # Simulate a faster capture so the new map arrives inside the retry window.
        handler(Tick(device, device.screenshot(), first.context))
    assert screens.now(first) < original_deadline
    assert [page for page, _ in device.actions] == ['first-map', 'shop', 'next-map']


@pytest.mark.parametrize(('title', 'back'), [
    ('神秘一', '退出'), ('宁息之屿', '离开'), ('混沌之屿', '混沌离开'),
])
def test_island_exit_waits_without_clicking_and_selects_on_first_ready_map(fake_clock, title, back):
    run = run_with(opened=True, level=5)
    island = evidence(('六道椒图', title), ('六道椒图', back))
    next_map = evidence(('六道椒图', '唤息'), ('六道椒图', '鏖战'))
    loading = evidence(('liudao_map', '场景加载'))
    frames = [
        Frame('island', island, 'leaving'),
        Frame('leaving', island, after_captures=(2, 'loading')),
        Frame('loading', next_map | loading, after_captures=(2, 'map')),
        Frame('map', next_map, 'done'),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    handler(first)
    assert run.round.island_exit_pending
    for _ in range(4):
        handler(Tick(device, device.screenshot(), first.context))
        assert [page for page, _ in device.actions] == ['island']
    handler(Tick(device, device.screenshot(), first.context))
    assert not run.round.island_exit_pending
    assert [page for page, _ in device.actions] == ['island', 'map']


def test_copy_credits_one_level_when_success_appears_then_waits_for_map(fake_clock):
    run = run_with(opened=True, level=4, mystic=screens.Mystic.CONFIRM)
    confirm = evidence(('六道椒图', '神秘一'), ('六道椒图', '确定'))
    success = evidence(('liudao_mystic', '仿造成功'))
    frames = [
        Frame('confirm', confirm, 'applying'),
        Frame('applying', confirm, after_captures=(2, 'success')),
        Frame('success', success, 'closing'),
        Frame('closing', success, after_captures=(1, 'map')),
        Frame('map', evidence(('六道椒图', '唤息'), ('六道椒图', '星之屿')), 'done'),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    handler(first)
    for _ in range(2):
        handler(Tick(device, device.screenshot(), first.context))
        assert run.round.level == 4
    handler(Tick(device, device.screenshot(), first.context))
    assert run.round.level == 5 and run.round.island_exit_pending
    for _ in range(2):
        handler(Tick(device, device.screenshot(), first.context))
    assert run.round.level == 5 and not run.round.island_exit_pending
    assert [page for page, _ in device.actions] == ['confirm', 'success', 'map']


@pytest.mark.parametrize(('title', 'is_elite'), [('鏖战之屿', False), ('混沌之屿', True)])
def test_small_battle_only_retries_on_the_challenge_page(fake_clock, title, is_elite):
    run = run_with(opened=True)
    challenge = evidence(('六道椒图', title), ('六道椒图', '挑战小怪'), ('六道椒图', '阵容上锁'))
    loading = evidence(('liudao_map', '场景加载'))
    frames = [
        Frame('first', challenge, after_captures=(2, 'loading')),
        Frame('loading', challenge | loading, after_captures=(1, 'retry')),
        Frame('retry', challenge, 'in-battle'),
        Frame('in-battle', evidence(('battle', '准备_检测在战斗场景'))),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    handler(first)
    assert run.round.elite is is_elite
    for _ in range(2):
        handler(Tick(device, device.screenshot(), first.context))
        assert [page for page, _ in device.actions] == ['first']
    for _ in range(2):
        handler(Tick(device, device.screenshot(), first.context))
    assert [page for page, _ in device.actions] == ['first', 'retry']
    assert run.phase == 'BATTLE' and run.round.small_battle_reclick_at == 0


def test_skill_reward_updates_route_on_the_first_actionable_map(fake_clock):
    run = run_with(opened=True, level=3, refreshes=2)
    star = (700, 280, 30, 30)
    island_choices = evidence(('六道椒图', '唤息'), ('六道椒图', '鏖战'))
    island_choices[id(locator('六道椒图', '星之屿'))] = star
    frames = [
        Frame('reward', evidence(('六道椒图', '万相之赐'), ('六道椒图', '刷新'), ('六道椒图', '柔风一')), 'fade'),
        Frame('fade', evidence(('六道椒图', '万相之赐')), after_captures=(1, 'background')),
        Frame('background', evidence(('battle', '准备_检测在战斗场景')), after_captures=(1, 'map')),
        Frame('map', island_choices, 'done'),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    handler(first)
    for _ in range(2):
        handler(Tick(device, device.screenshot(), first.context))
        assert run.round.level == 3 and run.round.pick_pending
    handler(Tick(device, device.screenshot(), first.context))
    assert (run.round.level, run.round.refreshes, run.round.pick_pending) == (4, 0, None)
    assert device.actions[-1] == ('map', star)


def test_back_to_back_reward_pages_both_apply_the_selected_skill(fake_clock):
    run = run_with(opened=True, level=3)
    common = evidence(('六道椒图', '万相之赐'), ('六道椒图', '刷新'))
    frames = [
        Frame('first', common | evidence(('六道椒图', '柔风一')), 'second'),
        Frame('second', common | evidence(('六道椒图', '柔风二')), 'map'),
        Frame('map', evidence(('六道椒图', '唤息'), ('六道椒图', '星之屿')), 'done'),
    ]
    handler, device, first = handler_on(fake_clock, frames, run)
    handler(first)
    handler(Tick(device, device.screenshot(), first.context))
    assert run.round.level == 4 and run.round.pick_pending[0] == 2
    handler(Tick(device, device.screenshot(), first.context))
    assert run.round.level == 5 and run.round.pick_pending is None
    assert [page for page, _ in device.actions] == ['first', 'second', 'map']


def test_visible_skill_card_can_be_retried_when_refresh_is_unavailable(fake_clock):
    run = run_with(level=3)
    frames = [Frame('reward', evidence(('六道椒图', '万相之赐'), ('六道椒图', '柔风一')))]
    device, tick = tick_on(fake_clock, frames)
    assert screens.reward(tick, run)
    assert not screens.reward(Tick(device, device.screenshot(), tick.context), run)
    fake_clock[0] += 3
    assert screens.reward(Tick(device, device.screenshot(), tick.context), run)
    assert len(device.actions) == 2 and run.round.level == 3


def test_active_battle_skips_map_and_island_recognition(fake_clock):
    frames = [Frame('battle', evidence(('battle', '准备_检测在战斗场景')))]
    run = run_with(opened=True)
    handler, device, tick = handler_on(fake_clock, frames, run)
    handler(tick)
    unrelated = {id(locator('六道椒图', key)) for key in ('唤息', '首领界面', '宁息之屿', '鏖战之屿')}
    assert run.phase == 'BATTLE' and not device.actions
    assert not any(marker in unrelated for _, marker in device.matches)


def test_midway_reads_level_from_battle_prep(fake_clock):
    run = run_with(resumed=True, pick_pending=(1, 0), refreshes=2)
    frames = [Frame('prep', evidence(('六道椒图', '备战界面'), ('六道椒图', '三级柔风'), ('六道椒图', '退出')), 'x')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.midway(tick, run)
    assert run.round.level == 3 and run.round.skill_checked and run.round.midway_refresh
    assert run.round.pick_pending is None and run.round.refreshes == 0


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
    assert screens.boss(tick, run)                     # challenge on the first ready frame
    assert run.round.boss_entering and run.give_ups == 0
    assert [name for name, _ in device.actions] == ['boss', 'prep', 'boss2']


def test_boss_still_gives_up_when_real_level_is_low(fake_clock):
    run = run_with(opened=True, level=2, level_verified=True)
    frames = [Frame('boss', evidence(('六道椒图', '首领界面'), ('六道椒图', '备战按钮'), ('六道椒图', '退出')), 'x')]
    device, tick = tick_on(fake_clock, frames)
    assert screens.boss(tick, run)
    assert device.actions[0][0] == 'boss'   # pressed 退出 (give-up path), not 备战
