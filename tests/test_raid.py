from tests.safe_config import SAFE_CONFIG
from dataclasses import replace
from datetime import datetime, timedelta
from itertools import product
import json
import pytest
from maaplus import App, DONE, ExecutionContext, TaskStatus, Tick
from yys.handlers.raid import Action, Phase, RaidRun
from yys.handlers.raid import Cell
from yys.handlers.raid import Strategy
from yys.decisions import GUILD_TZ
from yys.handlers.guild import GUILD_ALREADY_BEATEN, GuildHandler, guild
from yys.handlers.personal import PersonalHandler, personal
from yys.navigation import create_navigator
from yys.settings import Settings, load
from yys.steps import Outcome, Withdrawal
from yys.persistence import RefreshCooldown
from yys.tasks import register_tasks, find_task
from yys.ui import locator
from yys.ui.screens.raid.guild_board import GuildStampUI, RECOVERY_DISMISS, RECOVERY_POPUP
from yys.ui.screens.raid.personal_board import PersonalBoardReadUI, PersonalCells
from yys.ui.screens.raid.raid_target_dialog import GUILD_ATTACK_BUTTONS, PERSONAL_ATTACK_BUTTONS, guild_team_label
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


@pytest.mark.parametrize('expected_slot', [True, False], ids=['slot-match', 'wide-fallback'])
def test_personal_missed_selection_retries_only_the_cell_and_sends_one_attack(fake_clock, expected_slot):
    attack = PERSONAL_ATTACK_BUTTONS[7] if expected_slot else locator('个人突破', '个突_进攻')
    popup = {id(attack): (663, 639, 110, 38)}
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
    assert run.phase is Phase.ENTER_BATTLE and (run.attacks, run.completed) == (3, 3)
    with pytest.raises(TimeoutError, match='第 8 格已点击进攻，尚未确认入战'):
        for _ in range(70):
            advance()
    assert (run.attacks, run.completed) == (3, 3)
    assert [name for name, _ in device.actions] == ['board', 'missed', 'popup']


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
    from yys.handlers.personal import PersonalHandler
    spec = find_task(key)
    config = replace(getattr(Settings(), key), strategy='off', preset_enabled=True, preset='日常/个突')
    handler = (GuildHandler if key == 'guild' else PersonalHandler)(spec, config)
    board = evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0]))
    if key == 'guild':
        board.update(guild_card_row())
    board[id(locator(*handler.preset_entry))] = (1208, 537, 38, 37)
    return handler, board


def raid_popup(key, column=0):
    if key == 'personal':
        return evidence(('个人突破', '个突_进攻'))
    x, y = (606, 362) if column == 0 else (943, 362)
    return {id(GUILD_ATTACK_BUTTONS[column]): (x, y, 110, 38),
            id(guild_team_label(x, y)): (x - 138, y + 7, 69, 30)}


def test_guild_uses_only_the_solo_button_on_the_selected_column(fake_clock):
    handler, _ = raid_with_preset('guild')
    handler.settings = replace(handler.settings, preset_enabled=False)
    broad = locator('寮突', '进攻')
    frames = [
        Frame('personal_popup', {id(broad): (663, 504, 110, 38)}),
        Frame('other_column', raid_popup('guild', 1) | {id(broad): (943, 362, 110, 38)}),
        Frame('group_only', {id(guild_team_label(606, 362)): (468, 369, 69, 30)}),
        Frame('correct_popup', raid_popup('guild')),
    ]
    device = FakeDevice(frames, 'personal_popup', fake_clock)
    context = ExecutionContext('寮突')
    run = context.state['battle'] = RaidRun(phase=Phase.SELECT, target=0)
    for frame in frames:
        device.current = frame.name
        handler(Tick(device, device.screenshot(), context))
    assert device.actions == [('correct_popup', (606, 362, 110, 38))]
    assert run.phase is Phase.ENTER_BATTLE and run.attacks == 0


@pytest.mark.parametrize('opens', [True, False], ids=['opens-after-retry', 'still-unanswered'])
def test_guild_reselects_a_missed_card_with_fresh_positions(fake_clock, opens):
    handler, board = raid_with_preset('guild')
    handler.settings = replace(handler.settings, preset_enabled=False, times=6)
    stamp = id(GuildStampUI.失败印章)
    board[stamp] = {'results': [{'box': (705, 142, 14, 28)}]}
    moved = dict(board)
    moved[id(locator('guild_board', '左列亮卡'))] = (418, 155, 20, 13)
    moved[id(locator('guild_board', '右列亮卡'))] = (755, 155, 20, 13)
    moved[stamp] = {'results': [{'box': (705, 162, 14, 28)}]}
    device = FakeDevice([
        Frame('original', board, 'waiting'),
        Frame('waiting', moved, 'selected' if opens else None),
        Frame('selected', raid_popup('guild', 1)),
    ], 'original', fake_clock)
    context = ExecutionContext('寮突', started_monotonic=fake_clock[0])
    run = context.state['battle'] = RaidRun(completed=4, attacks=6)

    def advance():
        return handler(Tick(device, device.screenshot(), context))

    advance()
    assert run.phase is Phase.SELECT and run.target == 1
    for _ in range(5):
        advance()
    first = ('original', (851, 160, 190, 64))
    retry = ('waiting', (851, 180, 190, 64))
    assert device.actions == [first]
    if opens:
        for _ in range(4):
            advance()
            if run.phase is Phase.ENTER_BATTLE:
                break
        assert run.phase is Phase.ENTER_BATTLE
        assert device.actions == [first, retry, ('selected', (943, 362, 110, 38))]
    else:
        with pytest.raises(TimeoutError, match='重选两次.*未发起进攻'):
            for _ in range(75):
                advance()
        assert device.actions == [first, retry, retry]
    assert (run.attacks, run.completed) == (6, 4)


@pytest.mark.parametrize('limit', [0, 2])
def test_guild_respects_per_run_scroll_limit(fake_clock, limit):
    handler, board = raid_with_preset('guild')
    handler.settings = replace(handler.settings, preset_enabled=False, max_scrolls=limit)
    board[id(GuildStampUI.失败印章)] = {'results': [{'box': (705, 142, 14, 28)}, {'box': (1043, 142, 14, 28)}]}
    device = FakeDevice([Frame('board', board)], 'board', fake_clock)
    with App.from_runtime(device) as app:
        app.task('寮突', handler).submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.last_run.attacks == 0 and handler.last_run.phase is Phase.FINISHED
    assert device.actions == [('board', ((564, 520), (576, 280)))] * limit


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
    if key == 'guild' and screen == 'no_quota':
        for _ in range(10):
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


@pytest.mark.parametrize('key', ['guild', 'personal'])
@pytest.mark.parametrize(('phase', 'target_popup'), [
    (Phase.BOARD, False), (Phase.BOARD, True), (Phase.PRESET, False), (Phase.SELECT, True),
])
def test_breakthrough_zero_quota_stops_before_preset_or_attack(fake_clock, key, phase, target_popup):
    handler, board = raid_with_preset(key)
    current = datetime(2026, 12, 5, 15, 39, tzinfo=GUILD_TZ)
    if key == 'guild':
        handler.clock = lambda: current
        board[id(locator('guild_board', '击败次数'))] = {'text': '0/6'}
        board.update(evidence(RECOVERY_POPUP))
        board[id(locator('guild_board', '下一次数恢复'))] = {'text': '下一次数恢复00:04:56'}
    else:
        board[id(PersonalBoardReadUI.突破券数量)] = {'text': '0/30'}
    if target_popup:
        board.update(raid_popup(key))
    device = FakeDevice([Frame('board', board)], 'board', fake_clock)
    context = ExecutionContext(key, started_monotonic=fake_clock[0])
    run = context.state['battle'] = RaidRun(phase=phase, target=0, suspended_seconds_at_preset=0.0)

    result = handler(Tick(device, device.screenshot(), context))
    if key == 'guild':
        assert not device.actions
        result = handler(Tick(device, device.screenshot(), context))
        assert device.actions == [('board', RECOVERY_DISMISS)]
        assert handler.result.details['next_due'] == (current + timedelta(seconds=297)).timestamp()
        assert '15:43:57' in handler.result.reason
    else:
        assert not device.actions and '突破券' in handler.result.reason
    assert result is DONE and handler.result.status.value == 'skipped'
    assert '次数不足' in handler.result.reason and 'preset_application' not in context.state
    assert (run.attacks, run.completed) == (0, 0)


@pytest.mark.parametrize('arrival', ['tooltip', 'missed-click', 'panel-never-opens'])
def test_raid_preset_retry_is_limited_and_checks_for_the_tooltip(fake_clock, arrival):
    handler, board = raid_with_preset('guild')
    clear = 'opened' if arrival != 'panel-never-opens' else None
    frames = [
        Frame('board', board, 'covered' if arrival == 'tooltip' else 'ignored'),
        Frame('covered', board | evidence(RECOVERY_POPUP), 'ignored'),
        Frame('ignored', board, clear),
        Frame('opened', evidence(('preset', '预设滑块'), ('preset', '突破预设滑块'))),
    ]
    device = FakeDevice(frames, 'board', fake_clock)
    context = ExecutionContext('寮突', started_monotonic=fake_clock[0])

    def advance():
        for _ in range(30):
            handler(Tick(device, device.screenshot(), context))
            if device.current == 'opened':
                break

    if arrival == 'panel-never-opens':
        with pytest.raises(TimeoutError, match='点击后未打开队伍预设面板'):
            advance()
    else:
        advance()
        assert device.current == 'opened'
    expected = [('board', (1208, 537, 38, 37))]
    if arrival == 'tooltip':
        expected.append(('covered', RECOVERY_DISMISS))
    assert device.actions == [*expected, ('ignored', (1208, 537, 38, 37))]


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
        Frame('popup', raid_popup(key, column=1), 'fight'),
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
        if Cell.AVAILABLE in cells:
            assert decision.action is Action.ATTACK and decision.target == cells.index(Cell.AVAILABLE)
        elif Cell.UNKNOWN in cells:
            assert decision.action is Action.WAIT
        else:
            assert decision.action is Action.SCROLL
        assert guild(cells, attempts=False).action is Action.STOP
        assert guild(cells, selected=False).action is Action.STOP


def test_guild_skips_unselected_board_and_defers_until_noon(fake_clock):
    current = datetime(2026, 12, 4, 21, 32, tzinfo=GUILD_TZ)
    spec = find_task('guild')
    handler = GuildHandler(spec, Settings().guild, clock=lambda: current)
    hits = evidence((spec.group, spec.challenges[0]), ('guild_select', '选择阴阳寮')) | guild_card_row()
    device = FakeDevice([Frame('board', hits)], 'board', fake_clock)
    context = ExecutionContext('寮突')
    run = handler._new_run(Tick(device, device.screenshot(), context))
    context.state['battle'] = run
    handler(Tick(device, device.screenshot(), context))
    assert not device.actions and run.phase is Phase.FINISHED
    assert handler.result.status.value == 'skipped'
    assert handler.result.details['guild_renewal'] == 'no_targets'
    assert handler.result.details['next_due'] == datetime(2026, 12, 5, 12, tzinfo=GUILD_TZ).timestamp()


def test_guild_keeps_attacking_open_cards_under_breached_stamp(fake_clock):
    # Live 2026-12-05 21:46: 「已攻破」 at 90.62% progress with undefeated cards still on the board.
    handler, board = raid_with_preset('guild')
    handler.settings = replace(handler.settings, times=1, attack_limit=1, preset_enabled=False)
    handler.clock = lambda: datetime(2026, 12, 4, 21, 32, tzinfo=GUILD_TZ)
    handler.automatic = True
    breached = board | evidence(('guild_board', '已攻破'))
    device = FakeDevice([Frame('board', breached)], 'board', fake_clock)
    context = ExecutionContext('寮突')
    run = context.state['battle'] = RaidRun(completed=54, attacks=54)
    handler(Tick(device, device.screenshot(), context))
    assert device.actions and run.phase is Phase.SELECT
    assert handler.result is None or handler.result.reason != GUILD_ALREADY_BEATEN


def test_guild_finishes_breached_board_only_after_exhausted_scan(fake_clock, monkeypatch):
    current = datetime(2026, 12, 4, 21, 32, tzinfo=GUILD_TZ)
    spec = find_task('guild')
    handler = GuildHandler(spec, replace(Settings().guild, max_scrolls=1), clock=lambda: current)
    monkeypatch.setattr(handler, '_read_board', lambda tick: ((Cell.DEFEATED, Cell.DEFEATED),
                                                             ((0, 0, 1, 1), (0, 0, 1, 1))))
    hits = evidence((spec.group, spec.challenges[0]), ('guild_board', '已攻破'))
    device = FakeDevice([Frame('board', hits)], 'board', fake_clock)
    handler.automatic = True  # scheduled evening run: no win limit
    context = ExecutionContext('寮突')
    run = handler._new_run(Tick(device, device.screenshot(), context))
    run.completed = run.attacks = 54
    context.state['battle'] = run
    handler(Tick(device, device.screenshot(), context))
    assert run.phase is not Phase.FINISHED and run.scrolls == 1
    handler(Tick(device, device.screenshot(), context))
    assert run.phase is Phase.FINISHED
    assert handler.result.status.value == 'completed'
    assert handler.result.reason == GUILD_ALREADY_BEATEN
    assert handler.result.details['guild_renewal'] == 'no_targets'
    assert handler.result.details['next_due'] == datetime(2026, 12, 5, 12, tzinfo=GUILD_TZ).timestamp()
    assert (run.completed, run.attacks) == (54, 54)


@pytest.mark.parametrize('hour,minute,seconds_to_retry', [(15, 0, 271), (20, 58, 120), (21, 1, 271)])
def test_guild_rearms_from_two_in_game_recovery_readings(fake_clock, hour, minute, seconds_to_retry):
    current = datetime(2026, 12, 4, hour, minute, tzinfo=GUILD_TZ)
    spec = find_task('guild')
    handler = GuildHandler(spec, Settings().guild, clock=lambda: current)
    no_quota = evidence((spec.group, spec.challenges[0]), ('guild_board', '击败无次数'), ('guild_board', '击败次数说明'))
    reading = id(locator('guild_board', '下一次数恢复'))
    frames = [Frame('board', no_quota, 'first'),
              Frame('first', no_quota | {reading: {'text': '下一次数恢复00:04:31'}}, after_captures=(1, 'second')),
              Frame('second', no_quota | {reading: {'text': '下一次数恢复00:04:30'}})]
    device = FakeDevice(frames, 'board', fake_clock)
    with App.from_runtime(device) as app:
        app.task('寮突', handler).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('board', (339, 565, 26, 26))]
    assert handler.result.details == {'guild_renewal': 'cooldown',
                                      'next_due': (current + timedelta(seconds=seconds_to_retry)).timestamp(),
                                      'readings': ['下一次数恢复00:04:31', '下一次数恢复00:04:30']}


@pytest.mark.parametrize('automatic,hour,selects', [(True, 20, False), (True, 21, True), (False, 21, False)])
def test_guild_evening_removes_limits_only_for_automatic_runs(fake_clock, automatic, hour, selects):
    handler, board = raid_with_preset('guild')
    handler.settings = replace(handler.settings, times=1, attack_limit=1, preset_enabled=False)
    handler.clock = lambda: datetime(2026, 12, 4, hour, tzinfo=GUILD_TZ)
    handler.automatic = automatic
    device = FakeDevice([Frame('board', board)], 'board', fake_clock)
    context = ExecutionContext('寮突')
    run = context.state['battle'] = RaidRun(completed=1, attacks=1)
    handler(Tick(device, device.screenshot(), context))
    assert bool(device.actions) is selects
    assert run.progress_target == (None if selects else 1)
    if automatic and hour == 20:
        assert handler.result.details['next_due'] == datetime(2026, 12, 4, 21, tzinfo=GUILD_TZ).timestamp()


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
    frames = [
        Frame('home', evidence(('庭院灯笼', '加成'), ('庭院灯笼', '庭院灯笼')), 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'), ('进入突破界面', '结界突破')), 'personal'),
        Frame('personal', personal_page, 'popup' if key == 'personal' else 'guild'),
        Frame('guild', page, 'popup'),
        Frame('popup', raid_popup(key), 'prepare'),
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


@pytest.mark.parametrize('key', ['personal', 'guild'])
def test_raid_attack_limit_stops_after_the_current_loss_is_settled(key, fake_clock, monkeypatch):
    monkeypatch.setattr(RefreshCooldown, 'read', lambda self: 0)
    handler, board = raid_with_preset(key)
    handler.settings = replace(handler.settings, preset_enabled=False, attack_limit=1, times=2)
    failure = evidence(('结算', 'settlements/失败结算通用'))
    device = FakeDevice([
        Frame('board', board, 'popup'),
        Frame('popup', raid_popup(key), 'loading'),
        Frame('loading', after_captures=(2, 'fight')),
        Frame('fight', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', failure, 'duplicate'),
        Frame('duplicate', failure, 'end'),
        Frame('end', board, 'popup'),
    ], 'board', fake_clock)
    with App.from_runtime(device) as app:
        app.task(key, handler).submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.last_run.reason == '已达到进攻上限'
    assert (handler.last_run.attacks, handler.completed) == (1, 0)
    assert [scene for scene, _ in device.actions] == ['board', 'popup', 'result', 'duplicate']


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


@pytest.mark.parametrize('arrival', [
    'battle', 'confirm', 'already-checked', 'no-tickets', 'resend', 'settlement', 'late-battle',
])
def test_personal_retries_from_defeat_and_counts_only_new_entries(fake_clock, monkeypatch, arrival):
    monkeypatch.setattr(RefreshCooldown, 'read', lambda self: 0)
    settings = Settings(personal=replace(Settings().personal, strategy='drop', attack_limit=2))
    board = evidence(('个人突破', '达摩'), ('进入突破界面', '个人突破'), ('个人突破', '阵容解锁'))
    team = evidence(('个人突破', '配置队伍'), ('返回', '默认返回'))
    exit_confirm = evidence(('返回', '退出确认'))
    retry_box = (817, 548, 95, 30)
    defeat = evidence(('结算', 'settlements/失败结算通用')) | {
        id(locator('battle_retry_dialog', '个突_再次挑战')): retry_box,
    }
    reminder = evidence(('battle_retry_dialog', '不再提醒'), ('battle_retry_dialog', '确定按钮'))
    checked_reminder = evidence(('battle_retry_dialog', '个突_再次挑战确认'), ('battle_retry_dialog', '确定按钮'))
    blocked = evidence(('结算', 'guards/御魂满'))
    after_loading = 'stalled' if arrival in ('resend', 'settlement', 'late-battle') else arrival
    frames = [
        Frame('board', board, 'popup'),
        Frame('popup', raid_popup('personal'), 'prepare'),
        Frame('prepare', team, 'exit'),
        Frame('exit', exit_confirm, 'blocked'),
        Frame('blocked', defeat | blocked, after_captures=(1, 'defeat')),
        Frame('defeat', defeat, 'loading'),
        Frame('loading', defeat | team, after_captures=(2, after_loading)),
        Frame('confirm', reminder, 'checked-reminder'),
        Frame('checked-reminder', checked_reminder, 'same-confirm'),
        Frame('already-checked', checked_reminder, 'same-confirm'),
        Frame('same-confirm', checked_reminder, after_captures=(1, 'battle')),
        Frame('stalled', defeat, 'battle' if arrival == 'resend' else 'still-defeated'),
        Frame('still-defeated', defeat, 'battle' if arrival == 'late-battle' else 'retry-board'),
        Frame('retry-board', board, 'retry-popup'),
        Frame('retry-popup', raid_popup('personal'), 'battle'),
        Frame('battle', team, 'second-exit'),
        Frame('second-exit', exit_confirm, 'final-defeat'),
        Frame('final-defeat', defeat, 'end'),
        Frame('end', board),
        Frame('no-tickets', board | evidence(('个人突破', '突破无票'))),
    ]
    device = FakeDevice(frames, 'board', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['personal']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)

    assert ('defeat', (826, 489, 68, 65)) in device.actions
    expected = ['board', 'popup', 'prepare', 'exit', 'defeat']
    expected += {
        'confirm': ['confirm', 'checked-reminder'],
        'already-checked': ['already-checked'],
        'resend': ['stalled'],
        'settlement': ['stalled', 'still-defeated', 'retry-board', 'retry-popup'],
        'late-battle': ['stalled', 'still-defeated'],
    }.get(arrival, [])
    if arrival != 'no-tickets':
        expected += ['battle', 'second-exit', 'final-defeat']
    assert [name for name, _ in device.actions] == expected
    if arrival == 'confirm':
        assert ('confirm', (545, 350, 20, 20)) in device.actions
    if 'stalled' in expected:
        assert ('stalled', retry_box) in device.actions
    if 'still-defeated' in expected:
        assert ('still-defeated', (1028, 361, 240, 301)) in device.actions
    assert handler.last_run.attacks == handler.last_run.deliberate == (1 if arrival == 'no-tickets' else 2)
    assert handler.completed == 0
    reason = '个人突破次数不足，突破券已用完，补充后可再次挑战' if arrival == 'no-tickets' else '已达到进攻上限'
    assert handler.last_run.reason == reason


@pytest.mark.parametrize(('strategy', 'before', 'defeated'), [(Strategy.KEEP, 3, 8), (Strategy.DROP, 8, 0)])
def test_personal_dismisses_defeat_when_the_withdrawal_target_is_reached(fake_clock, strategy, before, defeated):
    handler = PersonalHandler(find_task('personal'), replace(Settings().personal, strategy=strategy.value))
    defeat = evidence(('结算', 'settlements/失败结算通用'), ('battle_retry_dialog', '个突_再次挑战'))
    board = evidence(('个人突破', '达摩'))
    device = FakeDevice([Frame('defeat', defeat, 'board'), Frame('board', board)], 'defeat', fake_clock)
    context = ExecutionContext('个人突破')
    run = context.state['battle'] = RaidRun(phase=Phase.BATTLE, target=defeated, strategy=strategy,
                                          previous_defeated=defeated, intent=Action.LOSE,
                                          withdrawal=Withdrawal.RESULT, deliberate=before, attacks=before + 1)
    handler(Tick(device, device.screenshot(), context))
    assert run.phase is Phase.RESULT and run.outcome is Outcome.FAILURE
    assert device.actions == [('defeat', (1028, 361, 240, 301))]
    handler(Tick(device, device.screenshot(), context))
    assert run.phase is Phase.BOARD and run.deliberate == before + 1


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


@pytest.mark.parametrize('outcome', ['confirm', 'ignored', 'changed'])
def test_personal_refresh_retries_only_on_the_original_board(tmp_path, fake_clock, monkeypatch, outcome):
    settings = replace(Settings().personal, strategy='drop', wait_timeout_ms=6000)
    cooldown = RefreshCooldown(tmp_path / 'personal.json')
    handler = PersonalHandler(find_task('personal'), settings, cooldown)
    page = evidence(('个人突破', '达摩'), ('个人突破', '刷新'))
    device = FakeDevice([
        Frame('board', page, 'waiting'),
        Frame('waiting', page, 'confirm' if outcome == 'confirm' else None),
        Frame('confirm', evidence(('个人突破', '刷新确认')), 'new'),
        Frame('new', page),
    ], 'board', fake_clock)
    waiting_board = b'new' if outcome == 'changed' else b'old'
    monkeypatch.setattr('yys.handlers.personal.opponent_name_pixels',
                        lambda tick: waiting_board if tick.image['frame'] == 'waiting' else b'old')
    context = ExecutionContext('个人突破', started_monotonic=fake_clock[0])
    run = context.state['battle'] = RaidRun(attacks=9, deliberate=9)

    def advance():
        return handler(Tick(device, device.screenshot(), context))

    advance()
    for _ in range(6):
        advance()
    assert run.phase is Phase.REFRESH and cooldown.read() == 0
    assert [frame for frame, _ in device.actions] == ['board']
    advance()
    expected = ['board'] if outcome == 'changed' else ['board', 'waiting']
    assert [frame for frame, _ in device.actions] == expected
    assert run.deliberate == 9 and cooldown.read() == 0
    if outcome == 'confirm':
        advance()
        assert run.phase is Phase.REFRESH_RETURN and cooldown.read() > 0
        advance()
        assert run.phase is Phase.BOARD and run.deliberate == 0
        expected.append('confirm')
    else:
        with pytest.raises(TimeoutError, match='REFRESH timed out; .*确认弹窗'):
            for _ in range(8):
                advance()
        assert cooldown.read() == 0
    assert [frame for frame, _ in device.actions] == expected
    assert run.attacks == 9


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
    assert handler._decide(tick, run, fresh).action is Action.WAIT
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
