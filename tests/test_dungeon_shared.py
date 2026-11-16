from dataclasses import replace
import pytest
from maaplus import App, DONE, GuardResult, Tick, script
from maaplus.task import ExecutionContext
from yys.settings import Settings
from yys.steps.preset import apply, offset
from yys.flows.qiling import summon
from yys.flows.qiling import CaptureHook
from yys.steps.dungeon_battle import Phase
from yys.guards import register_guards
from yys.team_guards import team_dialog_guard
from .fakes import FakeDevice, Frame, evidence


def test_preset_group_soul_confirm_team_deploy_sequence(fake_clock):
    panel = evidence(('预设阵容', '预设滑块'))
    frames = [Frame('entry', evidence(('预设阵容', '地鬼预设')), 'panel'),
              Frame('panel', panel, 'top'), Frame('top', panel, 'group'),
              Frame('group', panel, 'confirm'),
              Frame('confirm', evidence(('预设阵容', '更换确定')), 'applied'),
              Frame('applied', panel, 'team'),
              Frame('team', {**panel, **evidence(('预设阵容', '出战'))}, 'done'), Frame('done')]
    device = FakeDevice(frames, 'entry', fake_clock)
    results = []
    @script
    def run(s):
        results.append((yield from apply(s, '8-4')))
        return DONE
    with App.from_runtime(device) as app:
        app.task('preset', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert results == [True]
    assert [name for name, _ in device.actions] == ['entry','panel','top','group','confirm','applied','team']
    assert offset((417, 167, 515, 206), (934,192,25,26)) == (427,177,98,39)


@pytest.mark.parametrize('enabled', [False, True])
def test_qiling_summon_setting_and_no_purchase(fake_clock, enabled):
    config = replace(Settings().qiling, auto_summon=enabled)
    frames = [Frame('summon', evidence(('契灵', '全部召唤'), ('契灵', '契灵红叉')), 'stone' if enabled else 'done'),
              Frame('stone', evidence(('契灵', '鸣契召唤')), 'purchase'),
              Frame('purchase', evidence(('契灵', '购买鸣契石')), 'close'),
              Frame('close', evidence(('契灵', '契灵红叉')), 'done'),
              Frame('done', evidence(('契灵', '契灵之境')))]
    device = FakeDevice(frames, 'summon', fake_clock)
    results = []
    @script
    def run(s):
        results.append((yield from summon(s, config)))
        return DONE
    with App.from_runtime(device) as app:
        app.task('summon', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert results == [False]
    assert device.actions[0][0] == 'summon'
    if enabled:
        assert dict(device.actions)['purchase'] == (925,211,215,271)


def test_qiling_intermediate_compass_waits_15_seconds_clicks_once(fake_clock):
    device = FakeDevice([Frame('compass', evidence(('契灵','中级罗盘_图色')), 'same'),
                         Frame('same', evidence(('契灵','中级罗盘_图色')))], 'compass', fake_clock)
    capture = CaptureHook(replace(Settings().qiling, intermediate_compass=True))
    @script
    def run(s):
        for _ in range(50):
            yield from capture.run(s, Phase.BATTLE)
            yield
        return DONE
    with App.from_runtime(device) as app:
        app.task('capture', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert capture.intermediate_used
    assert len(device.actions) == 1
    assert device.captures >= 31


def test_qiling_compass_left_to_game_settings_by_default(fake_clock):
    device = FakeDevice([Frame('compass', evidence(('契灵','中级罗盘_图色')))], 'compass', fake_clock)
    capture = CaptureHook(Settings().qiling)
    @script
    def run(s):
        for _ in range(50):
            yield from capture.run(s, Phase.BATTLE)
            yield
        return DONE
    with App.from_runtime(device) as app:
        app.task('capture', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert not capture.intermediate_used
    assert device.actions == []


@pytest.mark.parametrize('name,key,group,markers', [
    ('组队战斗','team','副本组队',('默认邀请','组队确认','不再提醒')),
    ('契灵','qiling','契灵',('不再提醒1',)),
])
def test_auto_invite_global_guard_obeys_setting(name,key,group,markers):
    base = Settings()
    config = replace(getattr(base,key), **({'role':'leader'} if key == 'team' else {'mode':'leader'}), auto_invite=False)
    settings = replace(base, **{key: config})
    device = FakeDevice([Frame('prompt', evidence(*((group, marker) for marker in markers)))], 'prompt')
    tick = Tick(device, device.screenshot(), execution=ExecutionContext(task_name=name))
    assert team_dialog_guard(tick, settings) is GuardResult.ABORT
    assert not device.actions
    settings = replace(settings, **{key: replace(config, auto_invite=True)})
    tick = Tick(device, device.screenshot(), execution=ExecutionContext(task_name=name))
    assert team_dialog_guard(tick, settings) is GuardResult.HANDLED
    assert len(device.actions) == 1
