"""Offline channel selection, manual sign-in handoff and sensitive screenshot delivery."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from maaplus import App, ExecutionContext, GuardResult, Tick
import pytest

from tests.fakes import FakeDevice, Frame, evidence
from yys import bootstrap
from yys.console.service import ConsoleService
from yys.game_login import LOGIN_VERIFICATION, LoginVerificationRequired, login_target
from yys.guards import RecoveryGuard, register_guards
from yys.login_channels import NETEASE, TENCENT, package_channel
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.ui import locator


PACKAGE = {NETEASE: 'com.netease.onmyoji', TENCENT: 'com.tencent.tmgp.yys.zqb'}
SIGNED_IN = ('login', '监听游戏异常_游戏登录界面')


@pytest.mark.parametrize('channel', PACKAGE)
def test_resolve_package_only_starts_the_approved_channel(monkeypatch, channel):
    calls = []

    def adb(command):
        calls.append(command[4:])
        if command[4] == 'dumpsys':
            return 'ACTIVITY com.android.launcher/.Home'
        if command[4] == 'pm':
            return '\n'.join(f'package:{package}' for package in PACKAGE.values())
        return ''

    monkeypatch.setattr(bootstrap, 'adb', adb)
    defaults = Settings()
    config = replace(defaults, device=replace(defaults.device, channel=channel))
    effective = bootstrap.resolve_package(config, 'fake', 'adb')
    assert effective.device.package == PACKAGE[channel]
    assert package_channel(effective.device.package) == channel
    assert calls[-1] == ['monkey', '-p', PACKAGE[channel], '-c', 'android.intent.category.LAUNCHER', '1']
    other = NETEASE if channel == TENCENT else TENCENT
    calls.clear()
    wrong_account = replace(config, account_switch=replace(config.account_switch, channel=other))
    with pytest.raises(ValueError, match='设备渠道与已选择账号渠道不一致'):
        bootstrap.resolve_package(wrong_account, 'fake', 'adb')
    assert not calls


@pytest.mark.parametrize('channel', PACKAGE)
def test_recovery_waits_for_signed_in_entry_in_both_channels(channel, fake_clock):
    settings = Settings()
    config = replace(settings, device=replace(settings.device, package=PACKAGE[channel]))
    frames = [Frame('loading', evidence(SIGNED_IN, ('login', '进入游戏'), ('login', '登录载入')),
                    after_captures=(3, 'entry')),
              Frame('entry', evidence(SIGNED_IN, ('login', '进入游戏')), 'home'),
              Frame('home', evidence(('courtyard', '庭院灯笼_加成')))]
    runtime = FakeDevice(frames, 'loading', fake_clock)
    guard, context = RecoveryGuard(config), ExecutionContext('恢复演练')
    decisions = [guard(Tick(runtime, runtime.screenshot(), context)) for _ in range(6)]
    assert GuardResult.INVALIDATE in decisions
    assert [name for name, _ in runtime.actions] == ['entry']


@pytest.mark.parametrize(('channel', 'marker', 'text', 'qr'), [
    (TENCENT, '腾讯登录验证', '微信扫码登录', True),
    (NETEASE, '网易登录验证', '网易账号安全验证', False),
])
def test_recovery_recognizes_sdk_verification_without_tapping(channel, marker, text, qr):
    settings = Settings()
    cfg = replace(settings, device=replace(settings.device, package=PACKAGE[channel]))
    hits = evidence(SIGNED_IN, ('login', '进入游戏')) | {id(locator('login', marker)): {'text': text}}
    runtime = FakeDevice([Frame('verification', hits)], 'verification')
    with pytest.raises(LoginVerificationRequired) as caught:
        RecoveryGuard(cfg)(Tick(runtime, runtime.screenshot(), ExecutionContext('待验证')))
    assert caught.value.qr is qr and not runtime.actions


@pytest.mark.parametrize('maintenance', (False, True))
def test_login_verification_holds_worker_queue_without_repeating_or_clicking(tmp_path, monkeypatch, maintenance):
    from tests.test_game_maintenance import at
    from yys import game_maintenance

    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path / 'config.toml').write_text('[device]\npackage="com.tencent.tmgp.yys.zqb"\n'
        '[guards]\nauto_login=false\nrestart_on_disconnect=false\n', encoding='utf8')
    auth = {id(locator('login', '腾讯登录验证')): {'text': '微信扫码登录'}}
    runtime = FakeDevice([Frame('verification', auth)], 'verification')
    runtime.game_package = PACKAGE[TENCENT]

    def app_builder(**options):
        cfg = options['settings']
        app = App.from_runtime(runtime, navigator=create_navigator(cfg), trace=options.get('trace'))
        register_guards(app, cfg)
        return app

    service = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: at(9, 0), app_builder=app_builder,
                             discovery_runner=lambda *_a, **_kw: SimpleNamespace(returncode=1))
    try:
        service.add_device({'id': 'test', 'serial': 'fake'})
        service.enqueue('test', task='mail')
        if maintenance:
            item = service._pop_next_pending('test')
            item.status = 'maintenance_wait'
            item.game_maintenance = game_maintenance.record(at(7, 35), regular=True)
            service._handle_item_finished('test', item)
            service.scheduler.tick()
        else:
            service.start_device('test')
        service.pool.get('test').join(6)
        item, = service.get_queue('test')
        hold = service.list_devices()[0]['manual_hold']
        assert item['status'] == 'failed' and item['result']['details']['classification'] == LOGIN_VERIFICATION
        assert hold['run_id'] == item['run_id'] and '扫码' in hold['reason']
        assert not item['result']['details']['login_verification_image'] and not runtime.actions
    finally:
        service.close()


@pytest.mark.parametrize('permission', (None, False, True))
def test_notification_requires_explicit_permission_for_login_verification_image(tmp_path, monkeypatch, permission):
    from yys import notifications

    holder = notifications.PushNotifications(tmp_path)
    config = notifications.PushConfig(enabled=True, uid='offline', token='offline-token')
    monkeypatch.setattr(holder, '_load', lambda: config)
    monkeypatch.setattr(notifications, 'failure_image', lambda *_: b'approved screenshot')
    sent = []
    monkeypatch.setattr(holder, '_send_attempt', lambda delivery, *_: sent.append(delivery.image))
    notice = notifications.TaskNotice('登录演练', 'failed', '2026-12-09T09:00:00+08:00',
                                      error_category='账号登录待验证', login_verification_image=permission)
    delivery = notifications._Delivery(config, notice, lambda *_: None, None)
    try:
        holder._deliver(delivery)
        assert sent == [b'approved screenshot' if permission is True else b'']
    finally:
        holder.close()


def test_manual_login_failure_preserves_real_frame_for_console_and_optional_delivery(tmp_path):
    import numpy as np
    from yys.console.history import resolve_failure_image
    from yys.narration import TaskTraceSession
    from yys.notification_channels import failure_context, failure_image

    image = np.full((720, 1280, 3), 140, dtype=np.uint8)
    trace = TaskTraceSession(tmp_path / '.maaplus/runs', emit=lambda **_: None, device_id='test')
    report = trace.failure_report('登录演练', LoginVerificationRequired(image=image, qr=True), attempts=1)
    trace.close()
    frame = resolve_failure_image(tmp_path, trace.run_id, report.parent.name)
    assert frame and frame.name == 'login-last-frame.png'
    fields, directory = failure_context(tmp_path, trace.run_id, '登录演练')
    assert fields['stuck_class'] == LOGIN_VERIFICATION
    assert failure_image(tmp_path, trace.run_id, directory).startswith(b'\xff\xd8')


@pytest.mark.native
def test_reviewed_login_spinner_blocks_enter_button_without_scene_collisions():
    from tests.fixture_support import full_frame_paths
    from yys.diagnostics import image_runtime
    from yys.replay_device import load_frame
    from yys.ui.screens.common.login import ChannelLoginUI

    source = Path('tests/fixtures/live/login/capture-1b1f111f37edfa35.png')
    with image_runtime() as runtime:
        login = Tick(runtime, load_frame(source))
        assert login.match(ChannelLoginUI.进入游戏) and login.match(ChannelLoginUI.登录载入)
        assert login_target(login, TENCENT) is None
        for other in full_frame_paths():
            if other.parent == source.parent:
                continue
            tick = Tick(runtime, load_frame(other))
            assert not tick.match(ChannelLoginUI.登录载入), other
