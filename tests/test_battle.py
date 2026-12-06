from dataclasses import replace
import pytest
from maaplus import App, TaskFailedError, TaskStatus
from yys.guards import register_guards
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.steps import BuffRowsUI, ROWS
from yys.tasks import register_tasks
from yys.ui import locator
from yys.ui.screens.spirit.spirit_challenge import SpiritChallengeUI
from .fakes import FakeDevice, Frame, evidence


def test_auto_battle_waits_for_a_new_stable_observation_after_cooldown(fake_clock):
    from maaplus import ExecutionContext, Tick
    from yys.steps import StableButton, auto_battle_step

    device = FakeDevice([Frame('battle', evidence(('自动战斗', '战斗界面鬼火8')))], 'battle', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    auto = StableButton()

    def observe():
        return auto_battle_step(Tick(device, device.screenshot(), context), auto)

    assert all(observe() for _ in range(3))
    assert len(device.actions) == 1 and len(device.matches) == 3
    assert all(not observe() for _ in range(9))  # Nine half-second ticks inside the five-second cooldown.
    assert len(device.actions) == 1 and len(device.matches) == 3
    assert observe() and len(device.actions) == 1
    assert observe() and len(device.actions) == 1
    assert observe() and len(device.actions) == 2


def solo_device(times, clock, failure=False, buffs=False, duplicate=False):
    challenge = evidence(('单人挑战','单人御魂觉醒'), ('单人挑战','单人副本上锁'))
    frames = []
    for i in range(times):
        next_page = f'challenge{i+1}' if i < times-1 else 'end'
        frames.append(Frame(f'challenge{i}', dict(challenge), f'prepare{i}'))
        frames.append(Frame(f'prepare{i}', evidence(('准备','准备')), f'battle{i}'))
        frames.append(Frame(f'battle{i}', evidence(('准备','检测在战斗场景')), after_captures=(2,f'result{i}')))
        result = '失败结算通用' if failure else '单人副本结算'
        if duplicate:
            frames.append(Frame(f'result{i}', evidence(('结算','settlements/'+result)), f'duplicate{i}'))
            frames.append(Frame(f'duplicate{i}', evidence(('结算','settlements/'+result)), f'reward{i}'))
        else:
            frames.append(Frame(f'result{i}', evidence(('结算','settlements/'+result)), f'reward{i}'))
        frames.append(Frame(f'reward{i}', evidence(('结算','settlements/通用达摩奖励')), next_page))
    frames.append(Frame('end', dict(challenge)))
    if buffs:
        # First challenge opens buff, verifies ON, closes, then challenge becomes available again.
        entry = id(locator('加成管理','挑战界面加成'))
        frames[0].hits[entry] = (20,30,30,30)
        frames[0].next_click = 'panel_off'
        label = evidence(('加成管理','御魂加成'))
        label[id(locator('加成管理','御魂加成'))] = (350,135,100,30)
        frames.extend([
            Frame('panel_off', {**label, id(BuffRowsUI.OFF_0):ROWS[0][2]}, 'panel_on'),
            Frame('panel_on', {**label, id(BuffRowsUI.ON_0):ROWS[0][2]}, 'ready'),
            Frame('ready', dict(challenge), 'prepare0'),
            Frame('off_panel_on', {**label, id(BuffRowsUI.ON_0):ROWS[0][2]}, 'off_panel_off'),
            Frame('off_panel_off', {**label, id(BuffRowsUI.OFF_0):ROWS[0][2]}, 'closed'),
            Frame('closed', dict(challenge)),
        ])
        end = next(frame for frame in frames if frame.name == 'end')
        end.hits[entry] = (20,30,30,30)
        end.next_click = 'off_panel_on'
    return FakeDevice(frames, 'challenge0', clock)


def run_solo(device, times, buffs=(), *, guards=None, **overrides):
    defaults = Settings()
    settings = Settings(solo=replace(defaults.solo, times=times, buffs=buffs, **overrides),
                        guards=guards or defaults.guards)
    app = App.from_runtime(device, navigator=create_navigator(settings))
    register_guards(app, settings)
    handle, handler = register_tasks(app, settings)['solo']
    handle.submit()
    return app, handle, handler


@pytest.mark.parametrize('unlocked', [True, False])
def test_solo_starts_only_after_verifying_the_requested_soul_stage(fake_clock, unlocked):
    from yys.ui.screens.soul.soul_selection import OROCHI_CARD_AREA

    device = solo_device(2, fake_clock)
    labels = id(locator('solo_challenge', '御魂层数列表'))
    band = id(locator('solo_challenge', '选中层数色带'))
    row = (129, 318, 76, 34)
    title = evidence(('soul_selection', '御魂页标题'))
    detailed = title | evidence(('solo_challenge', '八岐大蛇已选'))
    stage = detailed | {labels: {'box': row, 'text': '叁层'}}
    for name in ('challenge0', 'challenge1', 'end'):
        device.frames[name].hits.update(stage | {band: (193, 318, 25, 25)})
    selected = 'challenge0' if unlocked else 'locked'
    device.frames.update({
        'picker': Frame('picker', title | evidence(('soul_selection', '御魂选择界面')), 'before'),
        'before': Frame('before', stage | evidence(('solo_challenge', '单人御魂觉醒'))
                        | {band: (193, 110, 25, 25)}, selected),
        'locked': Frame('locked', stage | {band: (193, 318, 25, 25)}),
    })
    device.current = 'picker'
    app, _, handler = run_solo(device, 2, soul_stage='第3层')
    with app:
        if not unlocked:
            with pytest.raises(TaskFailedError, match='未出现可挑战的选中状态'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
    assert handler.completed == (2 if unlocked else 0)
    assert device.actions[:2] == [('picker', OROCHI_CARD_AREA), ('before', row)]
    if unlocked:
        assert [name for name, _ in device.actions if name in ('challenge0', 'challenge1')] == ['challenge0', 'challenge1']
    else:
        assert len(device.actions) == 2


@pytest.mark.parametrize('drifts_again', [False, True])
def test_solo_rechecks_the_requested_stage_after_locking(fake_clock, drifts_again):
    device = solo_device(1, fake_clock)
    labels = id(locator('solo_challenge', '御魂层数列表'))
    band = id(locator('solo_challenge', '选中层数色带'))
    row = (129, 318, 76, 34)
    stage = evidence(('soul_selection', '御魂页标题'), ('solo_challenge', '八岐大蛇已选'),
                     ('单人挑战', '单人御魂觉醒')) | {labels: {'box': row, 'text': '叁层'}}
    correct = stage | {band: (193, 318, 25, 25)}
    wrong = stage | {band: (193, 110, 25, 25)}
    unlocked = evidence(('单人挑战', '大蛇阵容解锁'))
    locked = evidence(('单人挑战', '大蛇阵容上锁'))
    device.frames.update({
        'before-lock': Frame('before-lock', correct | unlocked, 'wrong'),
        'wrong': Frame('wrong', wrong | locked, 'reselected'),
        'reselected': Frame('reselected', correct | (unlocked if drifts_again else locked),
                            'wrong-again' if drifts_again else 'prepare0'),
        'wrong-again': Frame('wrong-again', wrong | locked),
    })
    device.current = 'before-lock'
    app, handle, handler = run_solo(device, 1, soul_stage='第3层', lock_team=True)
    with app:
        app.run(interval=0)

    assert device.actions[:2] == [('before-lock', (10, 20, 30, 40)), ('wrong', row)]
    if drifts_again:
        assert str(handle.failure.error) == '开打前未确认「八岐大蛇 · 第3层」'
        assert device.actions[2:] == [('reselected', (10, 20, 30, 40))]
        assert handler.completed == 0
    else:
        assert ('reselected', (10, 20, 30, 40)) in device.actions
        assert handle.status is TaskStatus.DONE and handler.completed == 1


@pytest.mark.parametrize('restores_lock', [True, False])
def test_solo_reopens_the_stage_once_if_preset_deploy_hides_lock_controls(fake_clock, monkeypatch, restores_lock):
    from maaplus import CONTINUE
    from yys.handlers import battle

    device = solo_device(1, fake_clock)
    row = (129, 318, 76, 34)
    stage = evidence(('soul_selection', '御魂页标题'), ('solo_challenge', '八岐大蛇已选'),
                     ('单人挑战', '单人御魂觉醒')) | {
        id(locator('solo_challenge', '御魂层数列表')): {'box': row, 'text': '叁层'},
        id(locator('solo_challenge', '选中层数色带')): (193, 318, 25, 25),
    }
    reenter = (20, 20, 30, 30)
    device.frames['no-lock'] = Frame('no-lock', stage, 'reopened')
    frame = device.frames['challenge0']
    device.frames['reopened'] = Frame('reopened', stage | (frame.hits if restores_lock else {}), frame.next_click)
    device.current = 'no-lock'
    app, handle, handler = run_solo(device, 1, soul_stage='第3层', lock_team=True, preset_enabled=True, preset='1-1')
    presets = []

    def deploy(tick, config, **kwargs):
        presets.append(config.preset)
        return True

    def reopen(session):
        assert session.tick.click_area(reenter)
        yield CONTINUE

    monkeypatch.setattr(battle, 'optional_step', deploy)
    monkeypatch.setattr(handler, '_reopen_challenge', reopen)
    with app:
        app.run(interval=0)

    assert presets == ['1-1']
    assert device.actions[0] == ('no-lock', reenter)
    if restores_lock:
        assert device.actions[1] == ('reopened', (10, 20, 30, 40))
        assert handle.status is TaskStatus.DONE and handler.completed == 1
    else:
        assert isinstance(handle.failure.error, TimeoutError)
        assert '未确认阵容上锁' in str(handle.failure.error)
        assert len(device.actions) == 1 and handler.completed == 0


def test_sougenbi_does_not_adopt_a_picker_already_open_on_entry(fake_clock):
    from maaplus import CONTINUE, ExecutionContext, Tick
    from yys.handlers.battle import BattleRun, Phase
    from yys.handlers.sougenbi import PRESET_ENTRY, SougenbiHandler
    from yys.tasks import find_task

    handler = SougenbiHandler(find_task('sougenbi'), replace(Settings().sougenbi, preset_enabled=True))
    hits = evidence(('业原火', '业原火挑战'), PRESET_ENTRY, ('preset', '预设滑块'))
    device = FakeDevice([Frame('open', hits)], 'open', fake_clock)
    context = ExecutionContext('业原火', started_monotonic=fake_clock[0])
    context.state['battle'] = run = BattleRun(phase=Phase.PRESET)
    assert handler(Tick(device, device.screenshot(), context)) is CONTINUE
    assert 'preset_application' not in context.state and not device.actions
    assert run.phase is Phase.PRESET and not run.preset_applied


@pytest.mark.parametrize('cut_in', [False, True])
def test_battle_rechecks_the_preset_before_challenging_after_a_cut_in(fake_clock, cut_in):
    from maaplus import ExecutionContext, Tick
    from yys.handlers.battle import BattleHandler, BattleRun, Phase
    from yys.tasks import find_task

    spec = find_task('sougenbi')
    handler = BattleHandler(spec, replace(Settings().sougenbi, preset_enabled=True))
    device = FakeDevice([Frame('challenge')], 'challenge', fake_clock)
    context = ExecutionContext(spec.name, started_monotonic=fake_clock[0])
    context.state['preset_application'] = {'done': True}
    context.state['battle'] = run = BattleRun(completed=3, preset_applied=True, yielded=True)
    if cut_in:
        context.suspend_timeout(fake_clock[0])
        fake_clock[0] += 8
        context.resume_timeout(fake_clock[0])
    handler(Tick(device, device.screenshot(), context))
    assert run.completed == 3 and not device.actions
    assert run.phase is (Phase.PRESET if cut_in else Phase.LOCK)
    assert ('preset_application' in context.state) is not cut_in


def test_battle_preset_deadline_tracks_confirmed_progress(fake_clock):
    from maaplus import ExecutionContext, Tick
    from yys.handlers.battle import BattleHandler, BattleRun, Phase
    from yys.presets import observe_preset
    from yys.tasks import find_task

    handler = BattleHandler(find_task('solo'), Settings().solo)
    context = ExecutionContext('单人副本', started_monotonic=fake_clock[0])
    context.state['preset_application'] = {}
    device = FakeDevice([Frame('preset')], 'preset')
    tick = Tick(device, device.screenshot(), context)
    run = BattleRun(phase=Phase.PRESET)
    fake_clock[0] += 20
    observe_preset(tick, '已选中队伍')
    fake_clock[0] += 11
    handler._check_deadline(tick, run)
    fake_clock[0] += 20
    with pytest.raises(TimeoutError, match='PRESET .*未确认新的队伍预设进展'):
        handler._check_deadline(tick, run)


@pytest.mark.parametrize('times', [1,3,7])
def test_end_to_end_solo_count_with_duplicate_and_multi_layer_settlement(fake_clock, times):
    device = solo_device(times, fake_clock, duplicate=True)
    app, handle, handler = run_solo(device, times)
    with app:
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.completed == times
        assert device.current == 'end'
        assert len([x for x in device.actions if x[0].startswith('challenge')]) == times
        assert len(device.matches) == len(set(device.matches))  # one recognition per locator per tick


@pytest.mark.parametrize('result_visible', [False, True])
def test_disconnected_solo_round_counts_only_observed_settlement(fake_clock, result_visible):
    from yys.settings import GuardSettings

    device = solo_device(2, fake_clock)
    reconnect = 'battle_reconnect_dialog'
    device.frames['battle1'].after_captures = (2, 'offline')
    device.frames['offline'] = Frame(
        'offline', evidence((reconnect, '战斗断线'), (reconnect, '战斗已结束'), (reconnect, '战斗已结束确认')),
        'result1' if result_visible else 'end',
    )
    app, handle, handler = run_solo(device, 2, guards=GuardSettings(auto_login=False, restart_on_disconnect=False))
    with app:
        if result_visible:
            app.run(interval=0, max_duration=10000, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='返回挑战页后未见结算'):
                app.run(interval=0, max_duration=10000, raise_on_failure=True)
    assert handle.status is (TaskStatus.DONE if result_visible else TaskStatus.FAILED)
    assert handler.completed == (2 if result_visible else 1)
    assert [action for action, _ in device.actions if action.startswith('challenge')] == ['challenge0', 'challenge1']
    assert [action for action, _ in device.actions].count('offline') == 1


def test_failure_settlement_stops_and_verifies_buff_off(fake_clock):
    device = solo_device(1, fake_clock, failure=True, buffs=True)
    app, handle, handler = run_solo(device, 5, ('御魂加成',))
    with app, pytest.raises(TaskFailedError, match='失败结算'):
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
    assert handle.status is TaskStatus.FAILED
    assert handler.completed == 0
    assert device.current == 'closed'
    assert ('off_panel_on', ROWS[0][2]) in device.actions
    assert [a[0] for a in device.actions].count('ready') == 1


def test_success_also_turns_buff_off_before_done(fake_clock):
    device = solo_device(1, fake_clock, buffs=True)
    app, handle, handler = run_solo(device, 1, ('御魂加成',))
    with app:
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
    assert handler.completed == 1 and handle.status is TaskStatus.DONE
    assert device.current == 'closed'


def test_solo_challenges_on_the_first_frame_with_confirmed_lock_when_buffs_are_empty(fake_clock):
    device = solo_device(1, fake_clock)
    room = device.frames['challenge0']
    locked = dict(room.hits)
    room.hits.pop(id(locator('单人挑战', '单人副本上锁')))
    room.hits.update(evidence(('单人挑战', '单人副本解锁')))
    room.next_click = 'lock_animation'
    device.frames['lock_animation'] = Frame(
        'lock_animation', evidence(('单人挑战', '单人御魂觉醒')), after_captures=(2, 'locked'),
    )
    device.frames['locked'] = Frame('locked', locked, 'prepare0')
    app, handle, handler = run_solo(device, 1)
    with app:
        app.run(interval=0, raise_on_failure=True)
    assert handle.status is TaskStatus.DONE and handler.completed == 1
    assert [page for page, _ in device.actions[:2]] == ['challenge0', 'locked']
    lock_click, challenge_click = sorted(device.acted)[:2]
    assert challenge_click - lock_click == 3


def test_network_wait_during_settlement_preserves_the_confirmed_win(fake_clock):
    device = solo_device(1, fake_clock)
    device.frames['reward0'].next_click = 'connecting'
    device.frames['connecting'] = Frame(
        'connecting', {**device.frames['end'].hits, **evidence(('监听游戏异常', '正在连接'))},
        after_captures=(18, 'end'),
    )
    app, handle, handler = run_solo(device, 1, wait_timeout_ms=5000)
    with app:
        app.run(interval=0, raise_on_failure=True)
    assert handle.status is TaskStatus.DONE
    assert handler.completed == 1
    assert [scene for scene, _ in device.actions].count('challenge0') == 1
    assert all(scene != 'connecting' for scene, _ in device.actions)


def test_spirit_recovers_the_lock_controls_via_explore_before_challenge(fake_clock):
    spirit = evidence(('御灵', '御灵挑战按钮'), ('御灵', '御灵三层_已选择'), ('御灵', '御灵界面返回'),
                      ('spirit_challenge', '暗白藏主已选'))
    spirit[id(SpiritChallengeUI.spirit_title)] = (140, 19, 107, 38)
    locked = {**spirit, **evidence(('御灵', '御灵阵容上锁'))}
    device = FakeDevice([
        Frame('missing_controls', spirit, 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'), ('御灵', '御灵入口')), 'selection'),
        Frame('selection', evidence(('御灵', '御灵选择界面')), 'ready'),
        Frame('ready', locked, 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', evidence(('结算', 'settlements/御灵胜利结算')), 'end'),
        Frame('end', locked),
    ], 'missing_controls', fake_clock)
    defaults = Settings()
    settings = replace(defaults, spirit=replace(defaults.spirit, times=1))
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['spirit']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handle.status is TaskStatus.DONE and handler.completed == 1
    assert [scene for scene, _ in device.actions] == [
        'missing_controls', 'explore', 'selection', 'ready', 'result',
    ]


@pytest.mark.parametrize('response', ['immediate', 'delayed', 'retry'])
def test_spirit_retries_level_selection_only_if_the_first_click_was_unconfirmed(fake_clock, response):
    choice = ('御灵', '选择御灵三层')
    choose_level = evidence(('御灵', '御灵挑战按钮'), ('御灵', '御灵阵容上锁'), ('spirit_challenge', '暗白藏主已选'), choice)
    choose_level[id(SpiritChallengeUI.spirit_title)] = (140, 19, 107, 38)
    selected = {**choose_level, **evidence(('御灵', '御灵三层_已选择'))}
    device = FakeDevice([
        Frame('wrong_level', choose_level, 'selected' if response == 'immediate' else 'choosing'),
        Frame('choosing', choose_level, 'selected', after_captures=(2, 'selected') if response == 'delayed' else None),
        Frame('selected', selected, 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', evidence(('结算', 'settlements/御灵胜利结算')), 'end'),
        Frame('end', selected),
    ], 'wrong_level', fake_clock)
    defaults = Settings()
    settings = replace(defaults, spirit=replace(defaults.spirit, times=1, difficulty=3))
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['spirit']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)

    assert handle.status is TaskStatus.DONE and handler.completed == 1
    assert [page for page, _ in device.actions] == [
        'wrong_level', *(['choosing'] if response == 'retry' else []), 'selected', 'result',
    ]


def test_spirit_current_floor_confirms_stable_selection_and_keeps_it_between_rounds(fake_clock):
    page = evidence(('御灵', '御灵挑战按钮'), ('御灵', '御灵阵容上锁'), ('spirit_challenge', '暗黑豹已选'))
    page[id(SpiritChallengeUI.spirit_title)] = (145, 12, 85, 55)
    two = page | evidence(('spirit_challenge', '二层选中底纹'))
    three = page | evidence(('御灵', '御灵三层_已选择'))
    battle = evidence(('准备', '检测在战斗场景'))
    result = evidence(('结算', 'settlements/御灵胜利结算'))
    device = FakeDevice([
        Frame('changing', three, after_captures=(1, 'confirmed')),
        Frame('confirmed', two, 'first_battle'),
        Frame('first_battle', battle, after_captures=(1, 'first_result')),
        Frame('first_result', result, 'other_floor'),
        Frame('other_floor', three | evidence(('御灵', '选择御灵二层')), 'restored'),
        Frame('restored', two, 'second_battle'),
        Frame('second_battle', battle, after_captures=(1, 'second_result')),
        Frame('second_result', result, 'end'),
        Frame('end', two),
    ], 'changing', fake_clock)
    defaults = Settings()
    settings = replace(defaults, spirit=replace(defaults.spirit, times=2, boss='暗黑豹', difficulty=0))
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['spirit']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)

    assert handle.status is TaskStatus.DONE and handler.completed == 2
    assert handler.last_run.current_floor == 2
    assert handler.last_run.confirmed_challenge == {'boss': '暗黑豹', 'difficulty': 2}
    assert min(device.acted) >= 3
    assert [name for name, _ in device.actions] == ['confirmed', 'first_result', 'other_floor', 'restored', 'second_result']


@pytest.mark.parametrize('floors', [(), (1, 3)])
def test_spirit_current_floor_stops_when_screen_cannot_confirm_one_level(fake_clock, floors):
    from yys.handlers.spirit import FLOOR_MARKERS

    page = evidence(('御灵', '御灵挑战按钮'), ('御灵', '御灵阵容上锁'), ('spirit_challenge', '暗白藏主已选'))
    page[id(SpiritChallengeUI.spirit_title)] = (145, 12, 85, 55)
    page.update({id(FLOOR_MARKERS[floor]): (159, 121 * floor, 25, 25) for floor in floors})
    state = FakeDevice([Frame('page', page)], 'page', fake_clock)
    defaults = Settings()
    settings = replace(defaults, spirit=replace(defaults.spirit, difficulty=0, wait_timeout_ms=6000))
    with App.from_runtime(state, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['spirit']
        handle.submit()
        with pytest.raises(TaskFailedError, match='未确认「暗白藏主」当前选中的层数'):
            app.run(interval=0, raise_on_failure=True)

    assert handler.last_run.confirmed_challenge is None and state.actions == []


def test_lost_challenge_click_has_bounded_failure_no_click_storm(fake_clock):
    device = FakeDevice([Frame('stuck', evidence(('单人挑战','单人御魂觉醒'), ('单人挑战','单人副本上锁')))], 'stuck', fake_clock)
    app, handle, handler = run_solo(device, 2)
    with app, pytest.raises(TaskFailedError, match='点击挑战后 30 秒内未确认入战'):
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
    assert handler.completed == 0
    assert len(device.actions) == 1


@pytest.mark.parametrize('response', ('none', 'prepare', 'battle', 'settlement'))
def test_solo_check_for_an_entry_on_the_first_frame_past_the_configured_deadline(fake_clock, response):
    from maaplus import CONTINUE, ExecutionContext, Tick
    from yys.handlers.battle import BattleHandler, BattleRun, Phase
    from yys.tasks import find_task

    visible = {
        'none': {},
        'prepare': evidence(('准备', '准备')),
        'battle': evidence(('准备', '检测在战斗场景')),
        'settlement': evidence(('结算', 'settlements/单人副本结算')),
    }
    spec = find_task('solo')
    handler = BattleHandler(spec, replace(Settings().solo, start_wait_seconds=5))
    device = FakeDevice([Frame('deadline', visible[response])], 'deadline', fake_clock)
    context = ExecutionContext(spec.name, started_monotonic=fake_clock[0])
    active = {'soul_stage': '第3层'}
    previous = {'soul_stage': '第2层'}
    run = context.state['battle'] = BattleRun(phase=Phase.STARTING, completed=1,
                                              pending_challenge=active, confirmed_challenge=previous)
    fake_clock[0] += 5
    tick = Tick(device, device.screenshot(), context)

    if response == 'none':
        with pytest.raises(TimeoutError, match='点击挑战后 5 秒内未确认入战'):
            handler(tick)
        assert handler.current_phase == 'STARTING'
        assert run.confirmed_challenge == previous
        assert not device.actions
    else:
        assert handler(tick) is CONTINUE
        assert handler.current_phase == ('SETTLEMENT' if response == 'settlement' else 'BATTLE')
        assert run.confirmed_challenge == active
        assert run.pending_challenge is None
        assert len(device.actions) == (1 if response == 'settlement' else 0)
    assert handler.completed == 1


def test_solo_entry_wait_excludes_a_network_interruption(fake_clock):
    from maaplus import CONTINUE, ExecutionContext, Tick
    from yys.handlers.battle import BattleHandler, BattleRun, Phase
    from yys.tasks import find_task

    spec = find_task('solo')
    handler = BattleHandler(spec, replace(Settings().solo, start_wait_seconds=5))
    device = FakeDevice([Frame('waiting')], 'waiting', fake_clock)
    context = ExecutionContext(spec.name, started_monotonic=fake_clock[0])
    context.state['battle'] = BattleRun(phase=Phase.STARTING)
    context.state['network_resumed_from'] = 1000
    fake_clock[0] += 20
    assert handler(Tick(device, device.screenshot(), context)) is CONTINUE
    assert handler.current_phase == 'STARTING'
    assert handler.completed == 0 and not device.actions


def test_new_submission_starts_fresh_execution_count(fake_clock):
    device=solo_device(1,fake_clock)
    app,handle,handler=run_solo(device,1)
    with app:
        app.run(interval=0,max_duration=5000,raise_on_failure=True)
        first=handler.last_run
        device.current='challenge0'
        device.scene_captures=0
        handle.submit()
        app.run(interval=0,max_duration=5000,raise_on_failure=True)
        assert handler.completed==1
        assert handler.last_run is not first
