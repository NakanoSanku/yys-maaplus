from dataclasses import replace

from maaplus import App
import pytest

from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.ui import locator

from .fakes import FakeDevice, Frame, evidence


WECHAT_BUTTON = (473, 614, 57, 69)
PANEL = evidence(('share', '分享蓝票_分享返回')) | {
    id(locator('share', '绘卷微信按钮')): WECHAT_BUTTON,
}
PAINTING = evidence(('boss_scroll', '分享蓝票_绘卷分享'), ('share', '分享蓝票_分享返回'))
QR = evidence(('wechat_qr', '分享蓝票_微信关闭'))
REWARD = evidence(('reward_dialog', '一键每日_获得奖励'))


def returned():
    return [
        Frame('painting', PAINTING, 'detail'),
        Frame('detail', evidence(('gallery', '首领详情关闭'), ('gallery', '分享蓝票_式神绘卷')), 'gallery'),
        Frame('gallery', evidence(('gallery', '分享蓝票_图鉴首领'), ('gallery', '分享蓝票_图鉴返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ]


def run_task(frames, clock, **overrides):
    defaults = Settings()
    settings = replace(defaults, share=replace(defaults.share, **overrides))
    device = FakeDevice(frames, frames[0].name, clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['share']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result is not None
    return device, handler


def test_share_handles_already_visible_client_notice_before_opening_a_menu(fake_clock):
    notice = PAINTING | evidence(('share', '分享客户端未安装'))
    device, handler = run_task([Frame('notice', notice, 'detail'), *returned()], fake_clock)

    assert device.actions[0] == ('notice', (28, 30, 39, 35))
    assert [name for name, _ in device.actions] == ['notice', 'detail', 'gallery']
    assert handler.result.status is Status.SKIPPED
    assert handler.result.details['share_state'] == 'client_missing'
    assert handler.completed == 0


def test_share_leaves_qr_with_an_unconfirmed_origin_visible(fake_clock):
    device, handler = run_task([Frame('qr', QR | evidence(('庭院灯笼', '加成')))], fake_clock)

    assert device.actions == [] and handler.result.status is Status.SKIPPED
    assert handler.result.details['share_state'] == 'qr_origin_unconfirmed'


@pytest.mark.parametrize('seconds', [3, 5, 30])
def test_share_waits_for_feedback_when_the_click_leaves_the_screen_unchanged(fake_clock, seconds):
    frames = [Frame('panel', PANEL, 'unchanged'), Frame('unchanged', PANEL, 'painting'), *returned()]
    device, handler = run_task(frames, fake_clock, feedback_wait_seconds=seconds)

    assert [area for _, area in device.actions].count(WECHAT_BUTTON) == 1
    submission, back, *_ = sorted(device.acted)
    assert back - submission == 1 + seconds * 2
    assert device.current == 'home' and handler.result.status is Status.SKIPPED
    assert handler.result.details == {'share_state': 'feedback_unconfirmed', 'rewarded': False, 'qr_seen': False}


def test_share_resumes_confirmed_qr_without_pressing_wechat_again(fake_clock):
    frames = [Frame('qr', PAINTING | QR, 'receipt'), Frame('receipt', REWARD, 'painting'), *returned()]
    device, handler = run_task(frames, fake_clock)

    assert [name for name, _ in device.actions] == ['qr', 'receipt', 'painting', 'detail', 'gallery']
    assert handler.result.status is Status.COMPLETED
    assert handler.result.details == {
        'share_state': 'reward', 'rewarded': True, 'qr_seen': True, 'receipt': 'scroll_share_reward',
    }


def test_share_stops_after_bounded_qr_close_attempts(fake_clock):
    frames = [Frame('panel', PANEL, 'qr'), Frame('qr', QR)]
    device, handler = run_task(frames, fake_clock)

    assert [name for name, _ in device.actions] == ['panel', 'qr', 'qr']
    assert handler.result.status is Status.FAILED
    assert handler.result.details == {'share_state': 'qr_unclosed', 'rewarded': False, 'qr_seen': True}
