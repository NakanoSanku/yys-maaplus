from dataclasses import replace
import pytest
from maaplus import App, TaskFailedError, TaskStatus
from yys.guards import register_guards
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.steps.buffs import BuffRowsUI, ROWS
from yys.tasks import register_tasks
from yys.ui import locator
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


def run_solo(device, times, buffs=()):
    settings = Settings(solo=replace(Settings().solo, times=times, buffs=buffs))
    app = App.from_runtime(device, navigator=create_navigator(settings))
    register_guards(app, settings)
    handle, handler = register_tasks(app, settings)['solo']
    handle.submit()
    return app, handle, handler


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
