from tests.safe_config import SAFE_CONFIG
from dataclasses import replace
from itertools import product
import json
import pytest
from maaplus import App, ExecutionContext, TaskStatus, Tick
from yys.handlers.raid import Action, Phase, RaidRun
from yys.handlers.raid import Cell
from yys.handlers.raid import Strategy
from yys.handlers.guild import guild
from yys.handlers.personal import PersonalHandler, personal
from yys.navigation import create_navigator
from yys.settings import Settings, load
from yys.persistence import RefreshCooldown
from yys.tasks import register_tasks, find_task
from yys.ui import locator
from yys.ui.screens.raid.guild_board import GuildStampUI
from yys.ui.screens.raid.personal_board import PersonalCells
from .fakes import FakeDevice, Frame, evidence, guild_card_row


def eighth_opponent(fake_clock, frames):
    settings = replace(Settings().personal, strategy='off', times=9)
    handler = PersonalHandler(find_task('personal'), settings)
    board = evidence(('个人突破', '达摩'), ('个人突破', '刷新'), ('个人突破', '阵容上锁'))
    board.update({id(getattr(PersonalCells, f'defeated_{i}')): (10, 20, 30, 40) for i in range(7)})
    device = FakeDevice([Frame('board', board, 'missed'), *frames(board)], 'board', fake_clock)
    context = ExecutionContext('个人突破', started_monotonic=fake_clock[0])
    run = context.state['battle'] = RaidRun(completed=3, attacks=3)

    def advance():
        return handler(Tick(device, device.screenshot(), context))

    advance()
    assert run.phase is Phase.SELECT and run.target == 7
    return device, run, advance


def test_personal_missed_selection_retries_only_the_cell_and_sends_one_attack(fake_clock):
    popup = evidence(('个人突破', '个突_进攻'))
    def frames(board):
        return [Frame('missed', board, 'popup'), Frame('popup', popup),
                Frame('reward', board | popup | evidence(('结算', 'settlements/个突达摩结算'))),
                Frame('unknown', evidence(('个人突破', '达摩')))]
    device, run, advance = eighth_opponent(fake_clock, frames)
    for screen in ('reward', 'unknown'):
        device.current = screen
        for _ in range(8):
            advance()
    assert [screen for screen, _ in device.actions] == ['board']
    assert (run.attacks, run.completed) == (3, 3)
    device.current = 'missed'
    advance()
    assert len(device.actions) == 1
    advance()
    assert device.actions[0][1] == device.actions[1][1] == PersonalHandler.board_areas[7]
    assert run.phase is Phase.SELECT and run.attacks == 3
    for _ in range(4):
        advance()
    assert [name for name, _ in device.actions] == ['board', 'missed', 'popup']
    assert run.phase is Phase.BATTLE and (run.attacks, run.completed) == (4, 3)


def test_personal_rechecks_changed_board_before_selecting_a_different_opponent(fake_clock):
    def frames(board):
        return [Frame('missed', board | {id(PersonalCells.defeated_7): (10, 20, 30, 40)})]
    device, run, advance = eighth_opponent(fake_clock, frames)
    for _ in range(8):
        advance()
        if run.phase is Phase.BOARD:
            break
    assert run.phase is Phase.BOARD and run.target is None and len(device.actions) == 1
    advance()
    assert device.actions[-1] == ('missed', PersonalHandler.board_areas[8])
    assert (run.attacks, run.completed) == (3, 3)


def test_personal_ignored_reselections_stop_without_submitting_an_attack(fake_clock):
    device, run, advance = eighth_opponent(fake_clock, lambda board: [Frame('missed', board)])
    with pytest.raises(TimeoutError, match='第 8 格重选两次.*未发起进攻'):
        for _ in range(100):
            advance()
    assert (run.attacks, run.completed) == (3, 3)
    assert [screen for screen, _ in device.actions] == ['board', 'missed', 'missed']


def raid_with_preset(key):
    from yys.handlers.guild import GuildHandler
    from yys.handlers.personal import PersonalHandler
    spec = find_task(key)
    config = replace(getattr(Settings(), key), strategy='off', preset_enabled=True, preset='日常/个突')
    handler = (GuildHandler if key == 'guild' else PersonalHandler)(spec, config)
    board = evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0]))
    if key == 'guild':
        board.update(guild_card_row())
    board[id(locator(*handler.preset_entry))] = (1208, 537, 38, 37)
    return handler, board


def test_scrolled_guild_requires_visible_stationary_card_corners(fake_clock):
    handler, board = raid_with_preset('guild')
    handler.settings = replace(handler.settings, preset_enabled=False)
    board.pop(id(locator('guild_board', '左列亮卡')))
    board.pop(id(locator('guild_board', '右列亮卡')))
    device = FakeDevice([Frame('board', board)], 'board', fake_clock)
    context = ExecutionContext('guild')
    context.state['guild_scroll'] = (None, 0)
    run = context.state['battle'] = RaidRun()
    def advance():
        return handler(Tick(device, device.screenshot(), context))
    advance()
    assert run.phase is Phase.BOARD and not device.actions
    checked = {marker for capture, marker in device.matches if capture == 1}
    assert checked.isdisjoint((id(GuildStampUI.已突破印章), id(GuildStampUI.失败印章)))
    for y in (135, 150, 174):
        board[id(locator('guild_board', '左列亮卡'))] = (418, y, 20, 13)
        board[id(locator('guild_board', '右列亮卡'))] = (755, y, 20, 13)
        advance()
        assert run.phase is Phase.BOARD and not device.actions
    advance()
    assert run.phase is Phase.SELECT and device.actions == [('board', (514, 199, 190, 64))]


@pytest.mark.parametrize('key,screen', [
    ('personal', 'unknown'), ('guild', 'unknown'), ('personal', 'target_popup'), ('guild', 'target_popup'),
    ('personal', 'no_quota'), ('guild', 'no_quota'), ('guild', 'unselected'), ('personal', 'goal_reached'),
    ('personal', 'unowned_preset'), ('guild', 'different_entry'),
])
def test_raid_starts_no_preset_on_ineligible_screen(key, screen, fake_clock):
    handler, board = raid_with_preset(key)
    hits = dict(board)
    if screen == 'unknown':
        hits = evidence(handler.preset_entry)
    elif screen == 'no_quota':
        hits.update(evidence(('guild_board', '击败无次数') if key == 'guild' else ('personal_no_ticket_dialog', '突破无票')))
    elif screen == 'unselected':
        hits.update(evidence(('guild_select', '选择阴阳寮')))
    elif screen == 'target_popup':
        hits.update(evidence((handler.spec.group, handler.attack_key)))
    elif screen == 'unowned_preset':
        hits.update(evidence(('preset', '预设滑块')))
    elif screen == 'different_entry':
        del hits[id(locator(*handler.preset_entry))]
        hits.update(evidence(('预设阵容', '觉醒御魂预设')))
    device = FakeDevice([Frame('board', hits)], 'board', fake_clock)
    context = ExecutionContext(key)
    run = RaidRun(completed=handler.settings.times if screen == 'goal_reached' else 0)
    context.state['battle'] = run
    handler(Tick(device, device.screenshot(), context))
    terminal = screen in ('no_quota', 'unselected', 'goal_reached')
    assert run.phase is (Phase.FINISHED if terminal else Phase.BOARD)
    assert not device.actions and 'preset_application' not in context.state
    if key == 'guild' and screen in ('no_quota', 'unselected'):
        checked = {marker for _, marker in device.matches}
        assert checked.isdisjoint(id(locator('guild_board', name)) for name in ('左列亮卡', '右列亮卡'))
    if key == 'personal' and screen == 'no_quota':
        checked = {marker for _, marker in device.matches}
        assert id(locator('personal_board', 'cell_defeated_0')) not in checked


@pytest.mark.parametrize('key', ['personal', 'guild'])
@pytest.mark.parametrize('needs_scroll', [False, True])
def test_raid_finishes_preset_above_board_and_reselects_current_opponent(key, needs_scroll, fake_clock):
    handler, board = raid_with_preset(key)
    panel = evidence(('preset', '预设滑块'), ('preset', '突破预设滑块'), ('preset', '出战'))
    panel.update({
        id(locator('preset', '突破预设组名')): {'box': (655, 187, 71, 33), 'text': '【日常】'},
        id(locator('preset', '突破预设队名')): {'box': (800, 183, 92, 24), 'text': '2【个突】'},
        id(locator('preset', '突破选中小组边框')): (637, 183, 22, 22),
        id(locator('preset', '突破选中队伍边框')): (760, 176, 17, 26),
        id(locator('preset', '突破御魂快捷更换')): (1098, 185, 29, 29),
    })
    first_gone = ({id(GuildStampUI.失败印章): (705, 142, 14, 28)} if key == 'guild' else
                  {id(PersonalCells.defeated_0): (70, 180, 53, 34)})
    after_preset = {**board, **evidence(('preset', '预设出战成功')), **first_gone}
    device = FakeDevice([
        Frame('board', board, 'scrolled_panel' if needs_scroll else 'panel'),
        Frame('scrolled_panel', evidence(('preset', '预设滑块'), ('preset', '突破预设滑块')), 'panel'),
        Frame('panel', panel, 'verified'),
        Frame('verified', panel | evidence(('preset', '预设御魂已使用')), 'changed_board'),
        Frame('changed_board', after_preset, 'popup'),
        Frame('popup', evidence((handler.spec.group, handler.attack_key)), 'fight'),
        Frame('fight', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', evidence(('结算', 'settlements/' + handler.spec.success[-1])), 'end'),
        Frame('end', after_preset),
    ], 'board', fake_clock)
    with App.from_runtime(device) as app:
        app.task(key, handler).submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.completed == handler.last_run.attacks == 1
    expected = [('board', (1208, 537, 38, 37))]
    if needs_scroll:
        expected.append(('scrolled_panel', ((690, 220), (690, 506))))
    expected.extend([('panel', (1098, 185, 29, 29)), ('verified', (10, 20, 30, 40)),
                     ('changed_board', (851, 160, 190, 64) if key == 'guild' else handler.board_areas[1])])
    assert device.actions[:len(expected)] == expected
    assert [name for name, _ in device.actions].count('popup') == 1


@pytest.mark.parametrize('interruption', ['no_cut_in', 'cut_in', 'network', 'home'])
def test_raid_rechecks_equipment_only_after_the_screen_was_interrupted(interruption, fake_clock):
    handler, board = raid_with_preset('personal')
    device = FakeDevice([Frame('board', board, 'next'), Frame('next')], 'board', fake_clock)
    context = ExecutionContext('个人突破')
    run = RaidRun(yielded=True, suspended_seconds_at_preset=0.0)
    context.state.update(battle=run, preset_application={'done': True})
    if interruption == 'cut_in':
        context.suspend_timeout(0)
        context.resume_timeout(12)
    elif interruption == 'network':
        context.state['network_resumed_from'] = 0
    elif interruption == 'home':
        context.state['recovered_to_home'] = True
    handler(Tick(device, device.screenshot(), context))
    if interruption == 'no_cut_in':
        assert run.phase is Phase.SELECT
        assert device.actions == [('board', handler.board_areas[0])]
    else:
        assert run.phase is Phase.PRESET and run.target is None
        assert device.actions == [('board', (1208, 537, 38, 37))]


def test_reconnected_raid_never_attacks_from_an_unverified_opponent_popup(fake_clock):
    handler, _ = raid_with_preset('personal')
    device = FakeDevice([Frame('popup', evidence((handler.spec.group, handler.attack_key)))], 'popup', fake_clock)
    context = ExecutionContext('个人突破')
    context.state.update(battle=RaidRun(phase=Phase.SELECT, target=0), network_resumed_from=0)
    with pytest.raises(RuntimeError, match='无法确认已选对手'):
        handler(Tick(device, device.screenshot(), context))
    assert not device.actions


def test_deliberate_personal_loss_does_not_switch_equipment(fake_clock):
    handler, board = raid_with_preset('personal')
    del board[id(locator('个人突破', handler.spec.locked[0]))]
    board.update(evidence(('个人突破', handler.spec.unlocked[0])))
    device = FakeDevice([Frame('board', board)], 'board', fake_clock)
    context = ExecutionContext('个人突破')
    run = RaidRun(strategy=Strategy.DROP)
    context.state['battle'] = run
    handler(Tick(device, device.screenshot(), context))
    assert run.intent is Action.LOSE and run.phase is Phase.SELECT
    assert device.actions == [('board', handler.board_areas[0])]
    assert 'preset_application' not in context.state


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
        ('进入突破界面', '寮突一'), ('寮突', '寮突一'), ('寮突', '寮突上锁')) | guild_card_row()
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
    from yys.ui.screens.raid.personal_board import PERSONAL_AREAS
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
    from yys.handlers.personal import PersonalHandler
    from yys.handlers.raid import RaidRun
    from yys.handlers.raid import Phase
    config = replace(Settings().personal)
    cooldown = RefreshCooldown(tmp_path / 'personal.json')
    handler = PersonalHandler(find_task('personal'), config, cooldown)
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
    from yys.handlers.personal import level_strategy
    assert Settings().personal.strategy == 'auto'
    assert Settings().guild.strategy == 'off'
    order = [57, 58, 56, 55, 59, 60]
    meaning = {57: Strategy.KEEP, 58: Strategy.KEEP, 56: Strategy.OFF,
               55: Strategy.OFF, 59: Strategy.DROP, 60: Strategy.DROP}
    markers = {id(locator('个人突破', f'jb{level}')): level for level in order}
    checked = []

    def match(marker):
        level = markers[id(marker)]
        checked.append(level)
        return SimpleNamespace(boxes=(None,) * counts[level])

    tick = SimpleNamespace(match=match, state={})
    handler = PersonalHandler(find_task('personal'), Settings().personal)
    for values in product((0, 3, 4, 9), repeat=6):
        counts = dict(zip(order, values))
        checked.clear()
        qualified = [level for level in order if counts[level] >= 4]
        expected = meaning[qualified[0]] if qualified else Strategy.OFF
        assert level_strategy(counts) is expected, counts
        assert handler._board_strategy(tick) is expected, counts
        if all(counts[level] < 4 for level in (57, 58, 59, 60)):
            assert checked == [57, 58, 59, 60]
    assert level_strategy({}) is Strategy.OFF


@pytest.mark.parametrize('configured', ['off', 'keep', 'drop', 'auto'])
def test_strategy_logs_follow_the_configured_or_automatic_board_lifetime(configured):
    from types import SimpleNamespace
    from yys.narration import StepNarrator

    entries = []
    narrator = StepNarrator(lambda **entry: entries.append(entry), task_name='个人突破')
    trace = SimpleNamespace(write=lambda event, **fields: narrator.feed(event, fields))
    levels = {59: 5, 57: 3}
    markers = {id(locator('个人突破', f'jb{level}')): level for level in (55, 56, 57, 58, 59, 60)}

    def match(marker):
        level = markers.get(id(marker))
        return SimpleNamespace(boxes=(None,) * levels.get(level, 0)) if level is not None else False

    handler = PersonalHandler(find_task('personal'), replace(Settings().personal, strategy=configured))
    tick = SimpleNamespace(state={}, context=SimpleNamespace(task_name='个人突破'), runtime=SimpleNamespace(trace=trace),
                           match=match)
    run = RaidRun()
    fresh = [Cell.AVAILABLE] * 9
    handler._decide(tick, run, fresh)
    if configured != 'auto':
        # An unrelated decision in between would allow the narrator to repeat the first message.
        trace.write('logic.step', task='个人突破', message='已核对对手')
    handler._decide(tick, run, [Cell.DEFEATED] * 9)
    handler._decide(tick, run, fresh)
    # A confirmed manual refresh also resets the board-specific failure counters.
    run.failures[2] = 3
    handler._reset_board(run)
    levels.update({59: 0, 57: 6})
    handler._decide(tick, run, fresh)
    assert run.failures == [0] * 9
    logs = [entry for entry in entries if entry['event'] == 'logic.step' and '策略' in entry['message']]
    if configured == 'auto':
        assert [(e['fields']['board'], e['fields']['strategy'], e['fields']['levels'][57]) for e in logs] == [
            (1, 'drop', 3), (2, 'drop', 3), (3, 'keep', 6)]
        assert [list(e['fields']['levels']) for e in logs] == [[57, 58, 56, 55, 59]] * 2 + [[57]]
        assert run.strategy is Strategy.KEEP
    else:
        assert len(logs) == 1 and configured in logs[0]['message']
        assert run.strategy is Strategy(configured)


def test_live_check_accepts_auto_strategy():
    from yys.diagnostics import validate_live_settings
    settings = load(SAFE_CONFIG)
    auto = replace(settings, personal=replace(settings.personal, strategy='auto'))
    validate_live_settings(auto, find_task('personal'), 1)
