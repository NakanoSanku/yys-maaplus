"""Daily flows that do what the Auto.js version did once their switch is on (2026-11-16)."""
from types import SimpleNamespace

from maaplus import App, DONE, TaskFailedError, script
import pytest

from yys.console.safety import require_config_approval
from yys.guards import IllustrationDownloadGuard, register_guards
from yys.handlers.agency import AgencyHandler
from yys.handlers.bond import BondHandler
from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.settings import Settings, parse_toml
from yys.tasks import register_tasks
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence

HOME = evidence(('庭院灯笼', '加成'))


def run_task(device, settings, key, *, guards=False):
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        if guards:
            register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        return handler


@pytest.mark.parametrize('config', ['', '[agency]\none_click = false', '[agency]\none_click = true'])
def test_agency_one_click_follows_the_legacy_order_and_cancels_confirmations(fake_clock, config):
    settings = parse_toml(config, source='config.toml')
    assert not hasattr(settings.agency, 'one_click')
    assert 'agency.one_click' not in settings.explicit_keys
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


def test_agency_continues_after_the_download_illustration_prompt_is_cancelled(fake_clock):
    agency = evidence(('庭院事务', '日常已点击'), ('庭院事务', '返回'))
    dialog = 'illustration_download_dialog'
    prompt = agency | evidence((dialog, 'illustration_download_title'), (dialog, 'illustration_download_cancel'))
    cancel = (460, 495, 108, 41)
    prompt[id(locator(dialog, 'illustration_download_cancel'))] = cancel
    frames = [
        Frame('prompt', prompt | evidence((dialog, 'illustration_download_unchecked')), 'checked'),
        Frame('checked', prompt, 'agency'),
        Frame('agency', agency, 'home'),
        Frame('home', HOME),
    ]
    device = FakeDevice(frames, 'prompt', fake_clock)
    handler = run_task(device, Settings(), 'agency', guards=True)
    assert handler.result.status is Status.SKIPPED
    assert device.actions == [('prompt', IllustrationDownloadGuard.CHECKBOX), ('checked', cancel),
                              ('agency', (10, 20, 30, 40))]
    assert device.current == 'home'


def test_agency_one_click_is_not_pressed_without_the_complete_marker(fake_clock):
    settings = Settings()
    frames = [Frame('agency', evidence(('庭院事务', '日常已点击'), ('庭院事务', '一键完成'), ('庭院事务', '返回')),
                    'home'),
              Frame('home', HOME)]
    device = FakeDevice(frames, 'agency', fake_clock)
    handler = run_task(device, settings, 'agency')
    assert handler.result.status is Status.SKIPPED
    assert device.actions == [('agency', (10, 20, 30, 40))]          # only 返回


def test_agency_resumed_receipt_is_distinct_from_a_new_bulk_submission(fake_clock):
    settings = Settings()
    frames = [
        Frame('receipt', evidence(('reward_dialog', '领取成功界面')), 'daily'),
        Frame('daily', evidence(('agency', '日常已点击'), ('agency', '返回')), 'home'),
        Frame('home', HOME),
    ]
    device = FakeDevice(frames, 'receipt', fake_clock)
    handler = run_task(device, settings, 'agency')

    assert [name for name, _ in device.actions] == ['receipt', 'daily']
    assert handler.result.reason == 'existing reward summary dismissed'
    assert handler.result.details == {'reward_seen': True, 'receipt': 'agency_success'}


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


@pytest.mark.parametrize(('config', 'text'), [
    ('', '春风有信，花开有期'),
    ('[bond]\nblessing = false', '春风有信，花开有期'),
    ('[bond]\nblessing = true\nblessing_text = "新年快乐"', '新年快乐'),
])
def test_bond_blessing_types_the_text_saves_and_submits(fake_clock, config, text):
    settings = parse_toml(config, source='config.toml')
    assert 'bond.blessing' not in settings.explicit_keys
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
    assert typed == [('dialog_typing', text)]
    assert device.current == 'end'


def test_bond_returns_to_courtyard_when_no_friends_can_be_blessed(fake_clock):
    frames = [
        Frame('home', HOME | evidence(('一键每日', '加号按钮'), ('一键每日', '加号按钮_好友')), 'friends'),
        Frame('friends', evidence(('一键每日', '吉闻图色')), 'jiwen'),
        Frame('jiwen', evidence(('一键每日', '吉闻界面')), 'friends_done'),
        Frame('friends_done', evidence(('一键每日', '吉闻图色'), ('一键每日', '吉闻图色_关闭')), 'end'),
        Frame('end', HOME),
    ]
    device = FakeDevice(frames, 'home', fake_clock)
    handler = run_task(device, Settings(), 'bond')
    assert handler.result.status is Status.SKIPPED
    assert handler.result.reason == '没有可祝福的好友'
    assert device.current == 'end'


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


def test_bond_can_run_without_approval_for_the_retired_switch(tmp_path):
    raw = '[guards]\nauto_login = false\nrestart_on_disconnect = false\n[bond]\nblessing = true\n'
    path = tmp_path / 'config.toml'
    settings = parse_toml(raw, source=path)
    require_config_approval(path, raw, settings, 'bond')
