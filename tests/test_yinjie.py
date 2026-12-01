from dataclasses import replace

from maaplus import App, TaskFailedError
import pytest

from yys.console.config_store import prepare_task_settings
from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import find_task, register_tasks
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence


@pytest.mark.parametrize('outcome', ['challenge', 'missing_receipt', 'disabled_challenge'])
def test_yinjie_changes_to_the_selected_preset_before_challenge(fake_clock, outcome):
    settings = replace(Settings(), yinjie=replace(Settings().yinjie, wait_timeout_ms=2500))
    settings, overrides = prepare_task_settings(settings, find_task('yinjie'), None,
                                                options={'team_preset': '寮活/阴界'})
    home = evidence(('庭院灯笼', '加成'), ('寄养', '阴阳寮'))
    guild = evidence(('寄养', '进入结界'), ('guild', '阴界之门入口'))
    hunting_map = evidence(('yinjie_map', '标题'), ('yinjie_map', '阴界之门入口'))
    detail = evidence(('yinjie_challenge', '标题'), ('yinjie_challenge', '关闭'), ('yinjie_challenge', '队伍预设'))
    challenge_button = evidence(('yinjie_challenge', '挑战'))
    soul = (501, 292, 27, 21)
    team_label = (222, 290, 71, 24)
    team_edge = id(locator('preset', '阴界选中队伍边框'))
    picker = detail | challenge_button | evidence(('preset', '阴界预设边框'), ('preset', '阴界出战')) | {
        id(locator('preset', '阴界预设组名')): {'box': (58, 198, 72, 32), 'text': '【寮活】'},
        id(locator('preset', '阴界选中小组边框')): (40, 198, 25, 25),
        id(locator('preset', '阴界预设队名')): {'box': team_label, 'text': '【阴界】'},
        id(locator('preset', '阴界御魂快捷更换')): soul,
    }
    receipt = evidence(('preset', '预设出战成功')) if outcome != 'missing_receipt' else {}
    ready_button = challenge_button if outcome != 'disabled_challenge' else {}
    frames = [
        Frame('home', home, 'guild'),
        Frame('guild', guild, 'map'),
        Frame('map', hunting_map, 'detail'),
        Frame('detail', detail | challenge_button, 'picker'),
        Frame('picker', picker | {team_edge: (162, 185, 17, 26)}, 'selected'),
        Frame('selected', picker | {team_edge: (162, 281, 17, 26)}, 'soul_applied'),
        Frame('soul_applied', picker | evidence(('preset', '预设御魂已使用')), 'deploy_receipt'),
        Frame('deploy_receipt', detail | ready_button | receipt, 'battle'),
        Frame('battle', {}),
    ]
    device = FakeDevice(frames, 'home', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings, overrides=overrides)['yinjie']
        handle.submit()
        if outcome == 'challenge':
            app.run(interval=0, raise_on_failure=True)
            assert handler.result.status is Status.COMPLETED
            assert handler.result.details == {'preset': '寮活/阴界', 'challenge_clicked': True}
        else:
            reason = '出战后未识别到设置成功' if outcome == 'missing_receipt' else '未识别到可点击'
            with pytest.raises(TaskFailedError, match=reason):
                app.run(interval=0, raise_on_failure=True)

    expected = ['home', 'guild', 'map', 'detail', 'picker', 'selected', 'soul_applied']
    if outcome == 'challenge':
        expected.append('deploy_receipt')
    assert [scene for scene, _ in device.actions] == expected
    assert dict(device.actions)['selected'] == soul


def test_yinjie_requires_a_configured_preset_before_starting():
    spec = find_task('阴界之门')
    with pytest.raises(ValueError, match='选择队伍预设'):
        prepare_task_settings(Settings(), spec, None)
    with pytest.raises(ValueError, match='选择队伍预设'):
        prepare_task_settings(Settings(), spec, None, options={'team_preset': False})
