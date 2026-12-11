from dataclasses import replace

from maaplus import App, TaskFailedError, TaskResult
import pytest

from yys.console.config_store import prepare_task_settings
from yys.handlers.common import Status
from yys.navigation import Scene, create_navigator
from yys.settings import Settings
from yys.tasks import INTERRUPT_PRIORITY, find_task, register_tasks
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence


@pytest.mark.parametrize('outcome', [
    'standalone', 'cut_in_settlement', 'cut_in_auto_return', 'cut_in_without_start',
    'pending_confirmation', 'confirmation_stays_open', 'wrong_confirmation', 'occupied_room',
    'missing_receipt', 'disabled_challenge',
])
def test_yinjie_changes_to_the_selected_preset_before_challenge(fake_clock, outcome):
    cut_in = outcome.startswith('cut_in_')
    shows_round_prompt = outcome in ('standalone', 'cut_in_settlement', 'pending_confirmation',
                                     'confirmation_stays_open', 'wrong_confirmation', 'occupied_room')
    settings = replace(Settings(), yinjie=replace(Settings().yinjie, wait_timeout_ms=6000))
    settings, overrides = prepare_task_settings(settings, find_task('yinjie'), None,
                                                options={'team_preset': '寮活/阴界'})
    home = evidence(('庭院灯笼', '加成'), ('寄养', '阴阳寮'))
    guild = evidence(('寄养', '进入结界'), ('guild', '阴界之门入口'))
    hunting_map = evidence(('yinjie_map', '标题'), ('yinjie_map', '阴界之门入口'))
    detail = evidence(('yinjie_challenge', '标题'), ('yinjie_challenge', '关闭'), ('yinjie_challenge', '队伍预设')) | {
        id(locator('yinjie_challenge', '开始轮数')): {'text': '36'},
    }
    challenge_button = evidence(('yinjie_challenge', '挑战'))
    confirm_box = (667, 412, 172, 51)
    room_challenge_box = (1188, 610, 55, 67)
    prompt_round = 31 if outcome == 'wrong_confirmation' else 36
    prompt = detail | {
        id(locator('yinjie_challenge', '起始轮次提示')): {'text': f'是否要从{prompt_round}轮战斗开始进行挑战？'},
        id(locator('yinjie_challenge', '起始轮次确定')): confirm_box,
    }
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
        Frame('deploy_receipt', detail | ready_button | receipt, 'after-click'),
    ]
    if outcome == 'cut_in_without_start':
        frames.append(Frame('after-click', detail | challenge_button))
    elif outcome == 'confirmation_stays_open':
        frames.append(Frame('after-click', prompt))
    else:
        fighting = evidence(('battle', '准备_检测在战斗场景'))
        start = 'confirm' if shows_round_prompt else 'loading'
        frames.append(Frame('after-click', detail | challenge_button, after_captures=(2, start)))
        if shows_round_prompt:
            room = evidence(('team_room', '协战队伍'), ('team_room', '阴界目标'), ('team_room', '第一队友空位')) | {
                id(locator('team_room', '组队挑战新版')): room_challenge_box,
            }
            if outcome != 'occupied_room':
                room.update(evidence(('team_room', '第二队友空位')))
            frames.extend([Frame('confirm', prompt, 'closing-prompt'),
                           Frame('closing-prompt', prompt, after_captures=(2, 'room')),
                           Frame('room', room, 'room-closing'),
                           Frame('room-closing', room, after_captures=(2, 'loading'))])
        next_page = 'results' if shows_round_prompt else 'returned'
        frames += [
            Frame('loading', after_captures=(7, 'fighting')),
            Frame('fighting', fighting, after_captures=(10, 'map_flash')),
            Frame('map_flash', hunting_map, after_captures=(1, 'last_wave')),
            Frame('last_wave', fighting, after_captures=(10, next_page)),
            Frame('results', evidence(('yinjie_result', '邮件发送提示')), 'returned'),
            Frame('returned', hunting_map | evidence(('yinjie_map', '返回')), 'guild-after'),
        ]
    if outcome == 'standalone':
        frames.extend([
            Frame('guild-after', guild | evidence(('庭院事务', '阴阳寮返回')), 'home-after'),
            Frame('home-after', home | evidence(('庭院灯笼', '庭院灯笼')), 'explore'),
            Frame('explore', evidence(('加成管理', '探索主界面加成'), ('进入突破界面', '结界突破')), 'personal'),
            Frame('personal', evidence(('personal_board', '达摩'), ('personal_board', '进入突破界面_个人突破'),
                                       ('进入突破界面', '寮突')), 'raid'),
            Frame('raid', evidence(('personal_board', '进入突破界面_寮突一'))),
        ])
    device = FakeDevice(frames, 'confirm' if outcome == 'pending_confirmation' else 'home', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings, overrides=overrides)['yinjie']
        assert handle.task.timeout is None
        host_ticks = []
        if cut_in:
            handle = type(handle)(handle.scheduler, replace(handle.task, priority=INTERRUPT_PRIORITY))

            def host(tick):
                host_ticks.append(tick.image['frame'])
                if len(host_ticks) == 1:
                    handle.submit()
                    return TaskResult.YIELD
                return TaskResult.DONE

            app.task('原任务', host, priority=10).submit()
        else:
            handle.submit()
        if outcome == 'standalone':
            def raid(tick):
                host_ticks.append(tick.image['frame'])
                return TaskResult.DONE

            app.task('寮突接续验证', raid, context=Scene.GUILD_BREAKTHROUGH, priority=5).submit()
        if outcome in ('standalone', 'cut_in_settlement', 'cut_in_auto_return', 'pending_confirmation'):
            app.run(interval=0, raise_on_failure=True)
            assert handler.result.status is Status.COMPLETED
            details = {'challenge_clicked': True, 'battle_returned': True, 'start_round': 36}
            if outcome != 'pending_confirmation':
                details['preset'] = '寮活/阴界'
            if cut_in:
                assert host_ticks == ['home', 'returned']
            if outcome == 'standalone':
                assert host_ticks == ['raid']
            assert handler.result.details == details
        else:
            reasons = {'missing_receipt': '出战后未识别到设置成功', 'disabled_challenge': '未识别到可点击',
                       'cut_in_without_start': '未确认阴界之门开战', 'confirmation_stays_open': '未确认阴界之门开战',
                       'wrong_confirmation': '挑战确认框显示第 31 轮', 'occupied_room': '未能.*确认单人挑战'}
            with pytest.raises(TaskFailedError, match=reasons[outcome]):
                app.run(interval=0, raise_on_failure=True)
            if cut_in:
                assert host_ticks == ['home', 'after-click']

    expected = ['home', 'guild', 'map', 'detail', 'picker', 'selected', 'soul_applied']
    if outcome == 'pending_confirmation':
        expected = ['confirm', 'room', 'results']
    elif outcome not in ('disabled_challenge', 'missing_receipt'):
        expected.append('deploy_receipt')
        if outcome == 'confirmation_stays_open':
            expected.append('after-click')
        elif outcome == 'occupied_room':
            expected.append('confirm')
        elif shows_round_prompt and outcome != 'wrong_confirmation':
            expected.extend(['confirm', 'room', 'results'])
    if outcome == 'standalone':
        expected.extend(['returned', 'guild-after', 'home-after', 'explore', 'personal'])
    assert [scene for scene, _ in device.actions] == expected
    actions = dict(device.actions)
    if 'selected' in expected:
        assert actions['selected'] == soul
    if 'confirm' in expected:
        assert actions['confirm'] == confirm_box
    if 'room' in expected:
        assert actions['room'] == room_challenge_box


@pytest.mark.parametrize('in_confirmation', [False, True])
def test_yinjie_skips_a_locked_start_round_without_changing_the_lineup(fake_clock, in_confirmation):
    defaults = Settings()
    settings = replace(defaults, yinjie=replace(defaults.yinjie, preset_enabled=True))
    detail = evidence(('yinjie_challenge', '标题'), ('yinjie_challenge', '关闭'), ('yinjie_challenge', '挑战'),
                      ('yinjie_challenge', '队伍预设'))
    detail[id(locator('yinjie_challenge', '开始轮数'))] = {'text': '31'}
    if in_confirmation:
        detail |= evidence(('yinjie_challenge', '起始轮次确定')) | {
            id(locator('yinjie_challenge', '起始轮次提示')): {'text': '是否要从31轮战斗开始进行挑战？'},
        }
    device = FakeDevice([Frame('detail', detail)], 'detail', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['yinjie']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.SKIPPED
        assert '第 31 轮' in handler.result.reason and '第 36 轮' in handler.result.reason
    assert not device.actions


def test_yinjie_requires_a_configured_preset_before_starting():
    spec = find_task('阴界之门')
    with pytest.raises(ValueError, match='选择队伍预设'):
        prepare_task_settings(Settings(), spec, None)
    with pytest.raises(ValueError, match='选择队伍预设'):
        prepare_task_settings(Settings(), spec, None, options={'team_preset': False})


def test_one_incorrect_round_frame_does_not_skip_36(fake_clock):
    from maaplus import script
    from yys.handlers.yinjie import verified_round

    device = FakeDevice([Frame('31', after_captures=(1, '36')), Frame('36')], '31', fake_clock)

    @script
    def check(s):
        assert (yield from verified_round(s, lambda tick: int(tick.image['frame']), 3000)) == 36

    with App.from_runtime(device) as app:
        app.task('核对阴界起始轮次', check).submit()
        app.run(interval=0, raise_on_failure=True)


def test_yinjie_stuck_after_battle_has_its_own_deadline(fake_clock):
    from maaplus import script
    from yys.handlers.yinjie import YinjieHandler

    device = FakeDevice([Frame('battle', evidence(('battle', '准备_检测在战斗场景')))], 'battle', fake_clock)
    config = replace(Settings().yinjie, battle_timeout_ms=2000)
    handler = YinjieHandler(config, create_navigator(Settings()))

    @script
    def check(s):
        yield from handler._wait_for_return(s)

    with App.from_runtime(device) as app:
        app.task('等待阴界返回', check).submit()
        with pytest.raises(TaskFailedError, match='开战后'):
            app.run(interval=0, raise_on_failure=True)
    assert device.captures <= 6
