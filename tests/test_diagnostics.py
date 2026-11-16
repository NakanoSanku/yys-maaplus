from tests.safe_config import SAFE_CONFIG
from dataclasses import replace

import pytest

from yys.diagnostics import validate_live_settings
from yys.settings import load
from yys.tasks import find_task


def test_live_profile_refuses_unsafe_settings():
    settings = load(SAFE_CONFIG)
    spec = find_task('solo')
    validate_live_settings(settings, spec, 1)
    for count in (None, 0):
        with pytest.raises(ValueError, match='times'):
            validate_live_settings(settings, spec, count)
    validate_live_settings(settings, spec, 30)
    for field, value in [('auto_login', True), ('restart_on_disconnect', True),
                         ('auto_confirm_kicked', True), ('invitations', 'accept')]:
        unsafe = replace(settings, guards=replace(settings.guards, **{field: value}))
        with pytest.raises(ValueError):
            validate_live_settings(unsafe, spec, 1)
    unsafe = replace(settings, solo=replace(settings.solo, buffs=('御魂加成',)))
    with pytest.raises(ValueError, match='buffs'):
        validate_live_settings(unsafe, spec, 1)


@pytest.mark.native
def test_inspect_png_cli_reports_scene_without_device(capsys):
    from yys.cli import main
    assert main([
        'inspect', '--image', 'tests/fixtures/live/courtyard/20261112T151027_589417.png',
        '--config', str(SAFE_CONFIG), '--group', 'LiveUI', '--scene',
    ]) == 0
    output = capsys.readouterr().out
    assert 'scene=COURTYARD' in output
    assert '"hit": false' in output and '"box": null' in output and '"score": null' in output


@pytest.mark.parametrize('overlay', [('庭院事务', '领取成功界面'), ('监听游戏异常', '正在连接')])
def test_single_step_navigation_refuses_observed_overlays(fake_clock, overlay):
    from maaplus import App
    from yys.diagnostics import navigation_step
    from yys.navigation import create_navigator, Scene
    from .fakes import FakeDevice, Frame, evidence
    settings = load(SAFE_CONFIG)
    device = FakeDevice([Frame('blocked', evidence(('庭院灯笼', '加成'), overlay))], 'blocked', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        with pytest.raises(RuntimeError, match='blocked by overlay'):
            navigation_step(app, Scene.BOUNTY)
    assert device.actions == []


def test_single_step_navigation_runs_global_guards(fake_clock):
    from maaplus import App
    from yys.diagnostics import navigation_step
    from yys.navigation import create_navigator, Scene
    from yys.guards import register_guards
    from .fakes import FakeDevice, Frame, evidence
    settings = load(SAFE_CONFIG)
    device = FakeDevice([Frame('fatal', evidence(('庭院灯笼', '加成'), ('监听游戏异常', '无体力')))], 'fatal', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        with pytest.raises(RuntimeError):
            navigation_step(app, Scene.BOUNTY)
    assert device.actions == []


def test_single_step_navigation_uses_app_graph_once(fake_clock):
    from maaplus import App
    from yys.diagnostics import navigation_step
    from yys.navigation import create_navigator, Scene
    from yys.guards import register_guards
    from .fakes import FakeDevice, Frame, evidence
    settings = load(SAFE_CONFIG)
    device = FakeDevice([
        Frame('mail', evidence(('领取邮箱', '无邮件'), ('领取邮箱', '红叉')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成')))], 'mail', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        navigation_step(app, Scene.COURTYARD)
    assert device.actions == [('mail', (10, 20, 30, 40))]
