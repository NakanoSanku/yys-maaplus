"""Daily flows that do what the Auto.js version did once their switch is on (2026-11-16)."""
from types import SimpleNamespace

from maaplus import App, DONE, script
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
JIWEN = evidence(('jiwen', '吉闻界面'))
BLESSING = evidence(('blessing_dialog', '标题'), ('blessing_dialog', '祝福按钮'), ('blessing_dialog', '关闭'))
EMPTY_BLESSING = BLESSING | evidence(('blessing_dialog', '赠言占位'))
EDITOR = evidence(('blessing_dialog', '编辑确认'))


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
    saved = BLESSING | {id(locator('blessing_dialog', '赠言内容')): {'text': text}}
    frames = [
        Frame('home', {**HOME, **evidence(('一键每日', '加号按钮'), ('一键每日', '加号按钮_好友'))}, 'friends'),
        Frame('friends', evidence(('一键每日', '吉闻图色')), 'jiwen'),
        Frame('jiwen', JIWEN | evidence(('jiwen', '一键祝福')), 'dialog'),
        Frame('dialog', EMPTY_BLESSING, 'keyboard'),
        Frame('keyboard', EDITOR, 'editor'),
        Frame('editor', EDITOR, 'dialog_saved'),
        Frame('dialog_saved', saved, 'reward'),
        Frame('reward', evidence(('一键每日', '获得奖励')), 'jiwen_done'),
        Frame('jiwen_done', JIWEN, 'friends_done'),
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
    assert typed == [('keyboard', text)]
    assert [name for name, _ in device.actions][3:8] == ['dialog', 'keyboard', 'editor', 'dialog_saved', 'reward']
    assert device.current == 'end'


def test_bond_refocuses_and_resends_greeting_when_the_first_save_is_empty(fake_clock):
    settings = Settings()
    saved = BLESSING | {id(locator('blessing_dialog', '赠言内容')): {'text': '春风有信 花开有期'}}
    device = FakeDevice([
        Frame('first', EMPTY_BLESSING, 'first_editor'),
        Frame('first_editor', EDITOR, 'second'),
        Frame('second', EMPTY_BLESSING, 'second_editor'),
        Frame('second_editor', EDITOR, 'saved'),
        Frame('saved', saved),
    ], 'first', fake_clock)
    handler = BondHandler(settings.bond, create_navigator(settings))
    device.controller.post_input_text = lambda text: device.job('input_text', text)

    @script
    def edit(s):
        assert (yield from handler.edit_blessing(s, None)) == handler.submit_blessing
        return DONE

    with App.from_runtime(device) as app:
        app.task('吉闻赠言重试', edit).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == [
        'first', 'input_text', 'first_editor', 'second', 'input_text', 'second_editor',
    ]
    assert [text for action, text in device.actions if action == 'input_text'] == [settings.bond.blessing_text] * 2
    assert device.current == 'saved'


@pytest.mark.parametrize('window_writes', [True, False])
def test_bond_tries_the_mumu_window_after_two_empty_native_writes(fake_clock, monkeypatch, window_writes):
    settings = Settings()
    focused = BLESSING | evidence(('blessing_dialog', '中央赠言光标'))
    filled = BLESSING | {id(locator('blessing_dialog', '赠言内容')): {'text': settings.bond.blessing_text}}
    device = FakeDevice([Frame('dialog', EMPTY_BLESSING, 'central_editor'),
                         Frame('central_editor', focused), Frame('filled', filled)], 'dialog', fake_clock)
    typed = []
    window_inputs = []

    def post_input_text(text):
        typed.append(text)
        return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))

    def input_mumu_text(controller, package, text):
        assert controller is device.controller
        assert package == device.game_package
        assert device.current == 'central_editor'
        window_inputs.append(text)
        if window_writes:
            device.current = 'filled'
        return window_writes

    monkeypatch.setattr('yys.handlers.bond.input_mumu_text', input_mumu_text)
    device.game_package = 'com.netease.onmyoji'
    device.controller.post_input_text = post_input_text
    handler = BondHandler(settings.bond, create_navigator(settings))

    @script
    def edit(s):
        receipt = yield from handler.edit_blessing(s, None)
        if window_writes:
            assert receipt == handler.submit_blessing
        else:
            assert receipt.status is Status.SKIPPED
            assert receipt.details['manual_input_required'] is True
        return DONE

    with App.from_runtime(device) as app:
        app.task('吉闻中央赠言未写入', edit).submit()
        app.run(interval=0, raise_on_failure=True)

    assert typed == [settings.bond.blessing_text] * 2
    assert window_inputs == [settings.bond.blessing_text]
    assert [scene for scene, _ in device.actions] == ['dialog']
    assert device.current == ('filled' if window_writes else 'central_editor')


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
    assert handler.result.reason == '吉闻页未显示可祝福的好友'
    assert device.current == 'end'


def test_gift_navigates_from_a_leftover_blessing_dialog(fake_clock):
    frames = [
        Frame('blocking_dialog', JIWEN | EMPTY_BLESSING, 'jiwen'),
        Frame('jiwen', JIWEN, 'friends'),
        Frame('friends', evidence(('friends', '吉闻图色'), ('jiwen', '吉闻图色_关闭')), 'home'),
        Frame('home', HOME | evidence(('一键每日', '加号按钮'), ('每周商店', '加号按钮_商店')), 'shop'),
        Frame('shop', evidence(('shop_gifts', '礼包屋'), ('shop_gifts', '商店日常')), 'daily'),
        Frame('daily', evidence(('shop_gifts', '首格每日礼包'), ('shop_gifts', '首格魂玉标价'),
                                ('商店购买', '返回庭院')), 'end'),
        Frame('end', HOME),
    ]
    device = FakeDevice(frames, 'blocking_dialog', fake_clock)
    handler = run_task(device, Settings(), 'shop', guards=True)
    assert handler.result.status is Status.COMPLETED
    assert handler.result.details['gift_state'] == 'paid_only'
    assert [name for name, _ in device.actions] == ['blocking_dialog', 'jiwen', 'friends', 'home', 'shop', 'daily']
    assert device.current == 'end'


@pytest.mark.parametrize(('initial', 'status', 'rewarded', 'reason', 'captures'), [
    ('reward', Status.COMPLETED, True, '吉闻祝福已提交', 3),
    ('reward_before_flicker', Status.COMPLETED, True, '吉闻祝福已提交', 5),
    ('jiwen', Status.COMPLETED, False, '吉闻祝福已提交', 5),
    ('dialog', Status.FAILED, None, '点击祝福后赠言弹窗仍在，游戏未反馈提交结果', 13),
    ('empty', Status.FAILED, None, '点击祝福后仍显示赠言占位文字，游戏未确认提交', 13),
    ('今日已祝福', Status.SKIPPED, None, '今日已祝福', 1),
    ('没有可祝福的好友', Status.SKIPPED, None, '没有可祝福的好友', 1),
    ('请输入祝福赠言', Status.FAILED, None, '请输入祝福赠言', 1),
])
def test_bond_settlement_uses_the_recognized_result(fake_clock, initial, status, rewarded, reason, captures):
    reward = evidence(('一键每日', '获得奖励'))
    dialog = JIWEN | BLESSING
    frames = [
        Frame('reward', reward, 'jiwen'),
        Frame('reward_before_flicker', reward, 'flash'),
        Frame('flash', JIWEN, after_captures=(1, 'closing')),
        Frame('closing', dialog, after_captures=(1, 'jiwen')),
        Frame('jiwen', JIWEN),
        Frame('dialog', dialog),
        Frame('empty', EMPTY_BLESSING),
        *[Frame(text, dialog | {id(locator('blessing_dialog', '提交提示')): {'text': text}})
          for text in ('今日已祝福', '没有可祝福的好友', '请输入祝福赠言')],
    ]
    device = FakeDevice(frames, initial, fake_clock)
    settings = Settings()
    handler = BondHandler(settings.bond, create_navigator(settings))

    @script
    def settle(s):
        result = yield from handler.wait_reward(s)
        assert result.status is status
        assert result.details.get('rewarded') is rewarded
        assert result.reason == reason
        return DONE

    with App.from_runtime(device) as app:
        app.task('吉闻祝福结算', settle).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.captures == captures
    assert [frame for frame, _ in device.actions] == ([initial] if rewarded else [])


def test_bond_can_run_without_approval_for_the_retired_switch(tmp_path):
    raw = '[guards]\nauto_login = false\nrestart_on_disconnect = false\n[bond]\nblessing = true\n'
    path = tmp_path / 'config.toml'
    settings = parse_toml(raw, source=path)
    require_config_approval(path, raw, settings, 'bond')
