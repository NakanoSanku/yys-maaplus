"""Daily flows that do what the Auto.js version did once their switch is on (2026-11-16)."""
from dataclasses import replace
from types import SimpleNamespace

from maaplus import App, DONE, TaskFailedError, script
import pytest

from yys.console.safety import active_safety_warnings
from yys.handlers.agency import AgencyHandler
from yys.handlers.bond import BondHandler
from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence

HOME = evidence(('庭院灯笼', '加成'))


def run_task(device, settings, key):
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        return handler


def test_agency_one_click_follows_the_legacy_order_and_cancels_confirmations(fake_clock):
    settings = Settings()
    settings = replace(settings, agency=replace(settings.agency, one_click=True))
    one_click = evidence(('庭院事务', '日常已点击'), ('庭院事务', '庭院事务完成'), ('庭院事务', '一键完成'))
    one_click[id(locator('庭院事务', '一键完成'))] = (1100, 600, 80, 80)
    frames = [
        Frame('agency', one_click, 'confirm'),
        Frame('confirm', evidence(('庭院事务', '一键完成取消')), 'confirm2'),
        Frame('confirm2', evidence(('庭院事务', '一键完成取消')), 'confirm3'),
        # A third confirmation is past the legacy limit of two cancels: it is left alone.
        Frame('confirm3', evidence(('庭院事务', '一键完成取消')), after_captures=(3, 'processing')),
        Frame('processing', evidence(('庭院事务', '日常已点击'), ('庭院事务', '返回')),
              'home', after_captures=(15, 'claimed')),
        Frame('claimed', evidence(('庭院事务', '领取成功界面')), 'sign'),
        Frame('sign', evidence(('庭院事务', '签到界面红叉')), 'back'),
        Frame('back', evidence(('庭院事务', '日常已点击'), ('庭院事务', '返回')), 'home'),
        Frame('home', HOME),
    ]
    device = FakeDevice(frames, 'agency', fake_clock)
    handler = run_task(device, settings, 'agency')
    assert handler.result.status is Status.COMPLETED
    assert handler.result.details['cancels'] == 2
    assert ('agency', (1100, 600, 80, 80)) in device.actions           # 一键完成 was clicked
    assert ('claimed', (570, 678, 140, 28)) in device.actions
    clicked = [name for name, _ in device.actions]
    assert clicked.count('confirm3') == 0
    assert 'processing' not in clicked
    assert device.current == 'home'


def test_agency_one_click_is_not_pressed_without_the_complete_marker(fake_clock):
    settings = Settings()
    settings = replace(settings, agency=replace(settings.agency, one_click=True))
    frames = [Frame('agency', evidence(('庭院事务', '日常已点击'), ('庭院事务', '一键完成'), ('庭院事务', '返回')),
                    'home'),
              Frame('home', HOME)]
    device = FakeDevice(frames, 'agency', fake_clock)
    handler = run_task(device, settings, 'agency')
    assert handler.result.status is Status.SKIPPED
    assert device.actions == [('agency', (10, 20, 30, 40))]          # only 返回


@pytest.mark.parametrize('missed', [False, True])
def test_agency_confirms_daily_tab_on_the_first_ready_frame(fake_clock, missed):
    button = evidence(('agency', '一键完成'))
    other = button | evidence(('agency', '日常未点击'))
    daily = button | evidence(('agency', '日常已点击'))
    device = FakeDevice([
        Frame('other', other, 'ignored' if missed else 'daily'),
        Frame('ignored', other, 'daily'),
        Frame('daily', daily),
    ], 'other', fake_clock)
    handler = AgencyHandler(Settings().agency, None)

    @script
    def run(s):
        assert (yield from handler.daily_tab(s))
        return DONE

    with App.from_runtime(device) as app:
        app.task('庭院事务切换日常页签', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.captures == (4 if missed else 2)
    assert [frame for frame, _ in device.actions] == (['other', 'ignored'] if missed else ['other'])
    assert sorted(device.acted) == ([1, 3] if missed else [1])


def test_bond_blessing_types_the_text_saves_and_submits(fake_clock):
    settings = Settings()
    settings = replace(settings, bond=replace(settings.bond, blessing=True, blessing_text='新年快乐'))
    typed = []
    frames = [
        Frame('home', {**HOME, **evidence(('一键每日', '加号按钮'), ('一键每日', '加号按钮_好友'))}, 'friends'),
        Frame('friends', evidence(('一键每日', '吉闻图色')), 'jiwen'),
        Frame('jiwen', evidence(('一键每日', '吉闻界面'), ('一键每日', '一键祝福')), 'dialog'),
        Frame('dialog', evidence(('一键每日', '祝福按钮')), 'dialog_typing'),
        Frame('dialog_typing', evidence(('一键每日', '祝福按钮')), 'dialog_saved'),
        Frame('dialog_saved', evidence(('一键每日', '祝福按钮')), 'reward'),
        Frame('reward', evidence(('一键每日', '获得奖励')), 'jiwen_done'),
        Frame('jiwen_done', evidence(('一键每日', '吉闻界面')), 'friends_done'),
        Frame('friends_done', evidence(('一键每日', '吉闻图色'), ('一键每日', '吉闻图色_关闭')), 'end'),
        Frame('end', HOME),
    ]
    device = FakeDevice(frames, 'home', fake_clock)

    def post_input_text(text):
        typed.append((device.current, text))
        return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))
    device.controller.post_input_text = post_input_text
    handler = run_task(device, settings, 'bond')
    assert handler.result.status is Status.COMPLETED, handler.result
    assert typed == [('dialog_typing', '新年快乐')]                     # typed after focusing the field
    assert device.current == 'end'


def test_bond_without_the_switch_sends_nothing(fake_clock):
    frames = [Frame('home', HOME)]
    device = FakeDevice(frames, 'home', fake_clock)
    handler = run_task(device, Settings(), 'bond')
    assert handler.result.status is Status.SKIPPED and 'blessing = false' in handler.result.reason
    assert device.actions == []


@pytest.mark.parametrize(('initial', 'rewarded', 'captures'), [
    ('reward', True, 3), ('reward_before_flicker', True, 5), ('jiwen', False, 5), ('dialog', None, None),
])
def test_bond_settlement_requires_a_confirmed_return_to_jiwen(fake_clock, initial, rewarded, captures):
    jiwen = evidence(('jiwen', '吉闻界面'))
    reward = evidence(('一键每日', '获得奖励'))
    dialog = jiwen | evidence(('blessing_dialog', '祝福按钮'))
    frames = [
        Frame('reward', reward, 'jiwen'),
        Frame('reward_before_flicker', reward, 'flash'),
        Frame('flash', jiwen, after_captures=(1, 'closing')),
        Frame('closing', dialog, after_captures=(1, 'jiwen')),
        Frame('jiwen', jiwen),
        Frame('dialog', dialog),
    ]
    device = FakeDevice(frames, initial, fake_clock)
    settings = Settings()
    handler = BondHandler(settings.bond, create_navigator(settings))

    @script
    def settle(s):
        assert (yield from handler.wait_reward(s)) is rewarded
        return DONE

    with App.from_runtime(device) as app:
        app.task('吉闻祝福结算', settle).submit()
        if captures is None:
            with pytest.raises(TaskFailedError, match='提交祝福后未确认返回吉闻页'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert device.captures == captures
    assert [frame for frame, _ in device.actions] == ([initial] if rewarded else [])


def test_the_new_switches_need_the_same_explicit_confirmation():
    settings = Settings()
    settings = replace(settings, agency=replace(settings.agency, one_click=True),
                       bond=replace(settings.bond, blessing=True),
                       illustration=replace(settings.illustration, confirm_enable=True))
    # The console checks each task under its own key (plans queue them one by one).
    assert 'agency.one_click' in {w['key'] for w in active_safety_warnings(settings, 'agency')}
    assert 'bond.blessing' in {w['key'] for w in active_safety_warnings(settings, 'bond')}
    assert 'illustration.confirm_enable' in {w['key'] for w in active_safety_warnings(settings, 'illustration')}
    assert 'agency.one_click' not in {w['key'] for w in active_safety_warnings(Settings(), 'agency')}
