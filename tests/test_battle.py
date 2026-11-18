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
    spirit = evidence(('御灵', '御灵挑战按钮'), ('御灵', '御灵三层_已选择'), ('御灵', '御灵界面返回'))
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
    choose_level = evidence(('御灵', '御灵挑战按钮'), ('御灵', '御灵阵容上锁'), choice)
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


def test_lost_challenge_click_has_bounded_failure_no_click_storm(fake_clock):
    device = FakeDevice([Frame('stuck', evidence(('单人挑战','单人御魂觉醒'), ('单人挑战','单人副本上锁')))], 'stuck', fake_clock)
    app, handle, handler = run_solo(device, 2)
    with app, pytest.raises(TaskFailedError, match='STARTING'):
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
    assert handler.completed == 0
    assert len(device.actions) == 1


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
