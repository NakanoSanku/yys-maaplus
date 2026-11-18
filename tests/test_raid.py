from tests.safe_config import SAFE_CONFIG
from dataclasses import replace
from itertools import product
import json
import pytest
from maaplus import App, TaskStatus
from yys.handlers.raid import Action
from yys.handlers.raid import Cell
from yys.handlers.raid import Strategy
from yys.handlers.raid import guild
from yys.handlers.raid import personal
from yys.navigation import create_navigator
from yys.settings import Settings, load
from yys.persistence import RefreshCooldown
from yys.tasks import register_tasks, find_task
from .fakes import FakeDevice, Frame, evidence


def test_every_personal_cell_state_combination():
    for cells in product(Cell, repeat=9):
        decision = personal(cells, (0,) * 9)
        if Cell.UNKNOWN in cells:
            assert decision.action is Action.WAIT
            continue
        remaining = [i for i, cell in enumerate(cells) if cell is not Cell.DEFEATED]
        assert decision.action is (Action.ATTACK if remaining else Action.WAIT)
        assert decision.target == (remaining[0] if remaining else None)


def test_every_personal_failure_counter_combination():
    for failures in product(range(4), repeat=9):
        decision = personal((Cell.AVAILABLE,) * 9, failures)
        remaining = [i for i, count in enumerate(failures) if count < 3]
        assert decision.action is (Action.ATTACK if remaining else Action.REFRESH)
        assert decision.target == (remaining[0] if remaining else None)


def test_strategy_boundaries_all_ninth_positions_and_counters():
    for index, deliberate, failures in product(range(9), range(11), range(8)):
        cells = [Cell.DEFEATED] * 9
        cells[index] = Cell.FAILED
        decision = personal(cells, (3,) * 9, strategy=Strategy.KEEP,
                            deliberate=deliberate, ninth_failures=failures)
        expected = Action.REFRESH if failures >= 6 else (Action.LOSE if deliberate < 4 else Action.ATTACK)
        assert decision.action is expected
        drop = personal(cells, (3,) * 9, strategy=Strategy.DROP, deliberate=deliberate)
        assert drop.action is (Action.REFRESH if deliberate >= 9 else Action.LOSE)
    for deadline, current in ((300, 299), (300, 300), (300, 301)):
        action = personal((Cell.AVAILABLE,) * 9, (3,) * 9, cooldown_until=deadline, now=current)
        assert action.action is (Action.WAIT if current < deadline else Action.REFRESH)
    assert personal((Cell.UNKNOWN,) * 9, (0,) * 9).action is Action.WAIT
    assert personal((Cell.AVAILABLE,) * 9, (0,) * 9, tickets=False).action is Action.STOP


def test_every_guild_viewport_combination():
    for cells in product(Cell, repeat=8):
        decision = guild(cells)
        if Cell.UNKNOWN in cells:
            assert decision.action is Action.WAIT
            continue
        remaining = [i for i, cell in enumerate(cells) if cell is not Cell.FAILED]
        if not remaining:
            assert decision.action is Action.SCROLL
        else:
            index = remaining[0]
            assert decision.action is (Action.STOP if cells[index] is Cell.DEFEATED else Action.ATTACK)
        assert guild(cells, attempts=False).action is Action.STOP
        assert guild(cells, selected=False).action is Action.STOP


def test_cooldown_survives_new_process_and_invalid_state_fails_closed(tmp_path):
    path = tmp_path / 'personal.json'
    assert RefreshCooldown(path).read() == 0
    RefreshCooldown(path).start(100)
    assert RefreshCooldown(path).read() == 400
    path.write_text(json.dumps({'refresh_until': -1}))
    with pytest.raises(ValueError):
        RefreshCooldown(path).read()


@pytest.mark.parametrize('key', ('personal', 'guild'))
def test_raid_fake_navigation_battle_duplicate_result_return(key, fake_clock, tmp_path, monkeypatch):
    monkeypatch.setattr(RefreshCooldown, 'read', lambda self: 0)
    settings = Settings()
    settings = replace(settings, **{key: replace(getattr(settings, key), times=1)})
    spec = find_task(key)
    personal_page = evidence(('个人突破', '达摩'), ('进入突破界面', '个人突破'),
                             ('个人突破', '阵容上锁'), ('进入突破界面', '寮突'))
    page = personal_page if key == 'personal' else evidence(
        ('进入突破界面', '寮突一'), ('寮突', '寮突一'), ('寮突', '寮突上锁'))
    attack = '个突_进攻' if key == 'personal' else '进攻'
    frames = [
        Frame('home', evidence(('庭院灯笼', '加成'), ('庭院灯笼', '庭院灯笼')), 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'), ('进入突破界面', '结界突破')), 'personal'),
        Frame('personal', personal_page, 'popup' if key == 'personal' else 'guild'),
        Frame('guild', page, 'popup'),
        Frame('popup', evidence((spec.group, attack)), 'prepare'),
        Frame('prepare', evidence(('准备', '准备')), 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', evidence(('结算', 'settlements/' + spec.success[-1])), 'duplicate'),
        Frame('duplicate', evidence(('结算', 'settlements/' + spec.success[-1])), 'end'),
        Frame('end', page),
    ]
    device = FakeDevice(frames, 'home', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        from yys.guards import register_guards
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.completed == 1
        assert handler.last_run.attacks == 1
        assert device.current == 'end'


def test_live_strategy_and_fodder_rejected():
    from yys.diagnostics import validate_live_settings
    settings = load(SAFE_CONFIG)
    for strategy in ('keep', 'drop'):
        with pytest.raises(ValueError):
            validate_live_settings(replace(settings, personal=replace(settings.personal, strategy=strategy)), find_task('personal'), 1)
    with pytest.raises(ValueError):
        validate_live_settings(replace(settings, exploration=replace(settings.exploration, fodder='n')), find_task('personal'), 1)


def test_three_failures_skip_target_and_duplicate_results_do_not_double_count(fake_clock, monkeypatch):
    from yys.handlers.raid import PERSONAL_AREAS
    monkeypatch.setattr(RefreshCooldown, 'read', lambda self: 0)
    settings = Settings(personal=replace(Settings().personal, times=1))
    page = evidence(('个人突破', '达摩'), ('进入突破界面', '个人突破'), ('个人突破', '阵容上锁'))
    frames = []
    for i in range(4):
        result = '失败结算通用' if i < 3 else '个突达摩结算'
        frames.extend([
            Frame(f'page{i}', page, f'popup{i}'),
            Frame(f'popup{i}', evidence(('个人突破', '个突_进攻')), f'result{i}'),
            Frame(f'result{i}', evidence(('结算', 'settlements/' + result)), f'duplicate{i}'),
            Frame(f'duplicate{i}', evidence(('结算', 'settlements/' + result)), f'page{i + 1}'),
        ])
    frames.append(Frame('page4', page))
    device = FakeDevice(frames, 'page0', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['personal']
        handle.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handler.last_run.failures[0] == 3
        assert handler.last_run.attacks == 4
        assert handler.completed == 1
    selected = [area for name, area in device.actions if name.startswith('page')]
    assert selected == [PERSONAL_AREAS[0]] * 3 + [PERSONAL_AREAS[1]]


def test_deliberate_loss_unlocks_and_withdraws_without_prepare(fake_clock, monkeypatch):
    monkeypatch.setattr(RefreshCooldown, 'read', lambda self: 0)
    settings = Settings(personal=replace(Settings().personal, strategy='drop'))
    board = evidence(('个人突破', '达摩'), ('进入突破界面', '个人突破'))
    frames = [
        Frame('locked', {**board, **evidence(('个人突破', '阵容上锁'))}, 'unlocked'),
        Frame('unlocked', {**board, **evidence(('个人突破', '阵容解锁'))}, 'popup'),
        Frame('popup', evidence(('个人突破', '个突_进攻')), 'team'),
        Frame('team', evidence(('个人突破', '配置队伍'), ('返回', '默认返回'), ('准备', '准备')), 'confirm'),
        Frame('confirm', evidence(('返回', '退出确认')), 'failure'),
        Frame('failure', evidence(('结算', 'settlements/失败结算通用')), 'end'),
        Frame('end', {**board, **evidence(('个人突破', '突破无票'))}),
    ]
    device = FakeDevice(frames, 'locked', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['personal']
        handle.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handler.completed == 0
        assert handler.last_run.deliberate == 1
        assert handler.last_run.failures == [0] * 9


def test_refresh_write_ahead_and_automatic_reset(tmp_path, fake_clock):
    from maaplus import Tick, ExecutionContext
    from yys.handlers.raid import RaidHandler
    from yys.handlers.raid import RaidRun
    from yys.handlers.raid import Phase
    config = replace(Settings().personal)
    cooldown = RefreshCooldown(tmp_path / 'personal.json')
    handler = RaidHandler(find_task('personal'), config, cooldown)
    page = evidence(('个人突破', '达摩'), ('个人突破', '刷新'), ('个人突破', '阵容上锁'))
    frames = [Frame('board', page, 'confirm'),
              Frame('confirm', evidence(('个人突破', '刷新确认')), 'new'), Frame('new', page)]
    device = FakeDevice(frames, 'board', fake_clock)
    context = ExecutionContext('refresh')
    context.state['battle'] = RaidRun(failures=[3] * 9)
    handler(Tick(device, device.screenshot(), context))
    assert context.state['battle'].phase is Phase.REFRESH
    assert cooldown.read() == 0
    handler(Tick(device, device.screenshot(), context))
    assert cooldown.read() > 0
    handler(Tick(device, device.screenshot(), context))
    assert context.state['battle'].failures == [0] * 9
    assert context.state['battle'].phase is Phase.BOARD


def test_level_strategy_follows_legacy_priority_and_threshold():
    from types import SimpleNamespace
    from yys.handlers.raid import level_strategy
    order = [57, 58, 56, 55, 59, 60]
    meaning = {57: Strategy.KEEP, 58: Strategy.KEEP, 56: Strategy.OFF,
               55: Strategy.OFF, 59: Strategy.DROP, 60: Strategy.DROP}
    for values in product((0, 3, 4, 9), repeat=6):
        counts = dict(zip(order, values))
        qualified = [level for level in order if counts[level] >= 4]
        expected = meaning[qualified[0]] if qualified else Strategy.OFF
        assert level_strategy(counts) is expected, counts
    assert level_strategy({}) is Strategy.OFF


def test_auto_strategy_is_detected_per_board_and_redetected_after_reset():
    from types import SimpleNamespace
    from yys.handlers.raid import RaidHandler
    from yys.handlers.raid import RaidRun
    from yys.ui import locator
    settings = Settings()
    assert settings.personal.strategy == 'auto'
    assert settings.guild.strategy == 'off'
    handler = RaidHandler(find_task('personal'), settings.personal)
    badges = {id(locator('个人突破', 'jb59')): 5, id(locator('个人突破', 'jb57')): 3}
    tick = SimpleNamespace(match=lambda target: SimpleNamespace(boxes=(None,) * badges.get(id(target), 0)))
    assert handler._board_strategy(tick) is Strategy.DROP
    manual = RaidHandler(find_task('personal'), replace(settings.personal, strategy='off'))
    assert manual._board_strategy(tick) is Strategy.OFF
    run = RaidRun(strategy=Strategy.KEEP)
    RaidHandler._reset_board(run)
    assert run.strategy is None


def test_live_check_accepts_auto_strategy():
    from yys.diagnostics import validate_live_settings
    settings = load(SAFE_CONFIG)
    auto = replace(settings, personal=replace(settings.personal, strategy='auto'))
    validate_live_settings(auto, find_task('personal'), 1)
