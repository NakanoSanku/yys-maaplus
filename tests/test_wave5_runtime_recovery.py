"""Recovery-chain regressions use replayed frames and stubbed emulator transport."""

from dataclasses import replace
from types import SimpleNamespace

from maaplus import App, CONTINUE, DONE, ExecutionContext, GuardResult, TaskFailedError, Tick
import pytest

from yys import bootstrap, game_maintenance as maintenance
from yys.console import worker as worker_bindings
from yys.console.models import read_json
from yys.console.service import ConsoleService
from yys.emulator_power import PowerSettings
from yys.emulators import Instance
from yys.game_login import LoginVerificationRequired
from yys.guards import RecoveryGuard, ResourceExhausted, register_guards
from yys.login_channels import TENCENT
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import find_task
from yys.ui import locator
from yys.ui.screens.common.server_disconnected_dialog import MaintenanceDialogUI
from yys.viewport import VIEWPORT_BLACK, ViewportRecoveryRequired
from yys.viewport_recovery import ViewportRecovery
from .fakes import FakeDevice, Frame, evidence
from .test_accounts import AccountDevice, account
from .test_console_control_races import SAFE, build_service
from .test_console_plans import run
from .test_game_maintenance import at
from .test_wave5_soul_capacity import PREEMPTIVE


DISCONNECT = ('server_disconnected_dialog', '断开游戏服务器')
HOME = ('courtyard', '庭院灯笼_加成')
LOGIN = ('login', '监听游戏异常_游戏登录界面')


def test_offline_standby_wakes_with_the_persisted_hardware_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path / 'config.toml').write_text(SAFE, encoding='utf-8')
    address, hardware_id = '127.0.0.1:16384', 'stable-hardware-id'
    runtime = FakeDevice([Frame('home')], 'home')
    actions = []
    running = True

    def discover(*_a, **_kw):
        return SimpleNamespace(returncode=0 if running else 1, stdout=hardware_id if running else '')

    def power_action(index, enabled):
        nonlocal running
        assert index == 0
        running = enabled
        actions.append('launch' if enabled else 'shutdown')

    adapter = SimpleNamespace(shutdown=lambda index: power_action(index, False),
                              launch=lambda index: power_action(index, True), adb_path=lambda: 'stub-adb')

    def resolve(serial, *, include_stopped=False):
        if serial == address and (running or include_stopped):
            return adapter, Instance('mumu', 0, '回放模拟器', address, running)

    def build(_settings, *, trace, **_kw):
        assert running
        return App.from_runtime(runtime, trace=trace), address, 'stub-adb'

    def register(app, _settings, **_kw):
        return {'mail': (app.task(find_task('mail').name, lambda _: DONE), SimpleNamespace(completed=1))}

    monkeypatch.setattr(worker_bindings, '_build_app', build)
    monkeypatch.setattr(worker_bindings, 'register_tasks', register)
    monkeypatch.setattr('yys.emulator_power.wait_for_boot', lambda path, serial: actions.append((path, serial)))
    service = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=discover)
    try:
        service.add_device({'id': 'd1', 'serial': address})
        power = service.pool.power
        power.resolve = resolve
        power._sleep(service._ensure_device('d1'), PowerSettings(enabled=True, action='shutdown'))
        assert power.standby.read()['d1']['identity'] == hardware_id and not running
        service.enqueue('d1', task='mail')
        run(service)
        assert actions == ['shutdown', 'launch', ('stub-adb', address)]
        assert service.get_queue('d1')[0]['status'] == 'done'
        assert not power.standby.read()
        assert read_json(service._devices_path, {})['devices'][0]['identity'] == hardware_id
    finally:
        service.close()


def test_recovered_courtyard_marker_reaches_host_after_bound_role_is_checked(fake_clock):
    runtime = AccountDevice(fake_clock)
    runtime.current = 'alogin'
    settings = Settings()
    profile = account('a')
    settings = replace(settings, account_switch=replace(settings.account_switch,
        **{key: profile[key] for key in ('login_id', 'server', 'role', 'channel')}))
    seen = []
    with App.from_runtime(runtime, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)

        def host(tick):
            seen.append(tick.state.pop('recovered_to_home', False))
            return DONE

        app.task(find_task('solo').name, host, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    assert seen == [True]
    assert not runtime.account_verification_pending
    assert [frame for frame, _ in runtime.actions] == ['alogin', 'ahome', 'aprofile']


@pytest.mark.parametrize('error', [LoginVerificationRequired(qr=True), maintenance.MaintenanceDetected({
    'reason': '例行维护', 'expected_at': '2026-12-10T09:00:00+08:00',
})])
def test_viewport_operation_preserves_login_or_maintenance_exception(error):
    settings = Settings()
    runtime = FakeDevice([Frame('loading')], 'loading')
    tick = Tick(runtime, runtime.screenshot(), ExecutionContext('测试任务'))

    def cold_start(_tick):
        raise error

    tick.state['viewport_recovery'] = cold_start
    viewport = ViewportRecovery(settings, create_navigator(settings), restart=None, squad_bound=lambda: False)
    with pytest.raises(type(error)) as caught:
        viewport(tick)
    assert caught.value is error


@pytest.mark.parametrize('dialog', ['disconnect', 'maintenance', 'qr'])
def test_viewport_cold_start_keeps_maintenance_disconnect_and_login_guards_active(dialog, monkeypatch, fake_clock):
    settings = Settings()
    settings = replace(settings, device=replace(settings.device, package='com.tencent.tmgp.yys.zqb'))
    home = evidence(HOME, ('courtyard', '式神录入口'))
    blocker = {
        'disconnect': evidence(DISCONNECT),
        'maintenance': {id(MaintenanceDialogUI.维护提示): {'text': '服务器正在维护'}},
        'qr': {id(locator('login', '腾讯登录验证')): {'text': '微信扫码登录'}},
    }[dialog]
    frames = [Frame('black', home), Frame('blocker', blocker, 'home'), Frame('home', home)]
    runtime = FakeDevice(frames, 'black', fake_clock)

    def start_app(package):
        runtime.current = 'blocker'
        return runtime.job('start_app', package)

    def no_soft_recovery(*_):
        yield from ()
        return False

    runtime.controller.post_start_app = start_app
    monkeypatch.setattr(ViewportRecovery, '_soft_recover', no_soft_recovery)
    monkeypatch.setattr('yys.viewport_recovery.dark_viewport', lambda image: image['frame'] == 'black')
    monkeypatch.setattr('yys.viewport.dark_viewport', lambda image: image['frame'] == 'black')
    played = []
    with App.from_runtime(runtime, navigator=create_navigator(settings)) as app, maintenance.supervising(lambda: at(16, 0, 10)):
        register_guards(app, settings)
        app.task('viewport', lambda tick: played.append(tick.image['frame']) or DONE, retries=0).submit()
        if dialog == 'disconnect':
            app.run(interval=0, raise_on_failure=True)
            assert played == ['home']
        else:
            with pytest.raises(TaskFailedError) as caught:
                app.run(interval=0, raise_on_failure=True)
            expected = maintenance.MaintenanceDetected if dialog == 'maintenance' else LoginVerificationRequired
            assert isinstance(caught.value.failures[0].error, expected)
            assert not played
    assert [frame for frame, _ in runtime.actions] == ['stop_app', 'start_app'] + (['blocker'] if played else [])


def test_battle_end_closes_a_recovery_generator_without_a_registered_script(fake_clock):
    reconnect = 'battle_reconnect_dialog'
    runtime = FakeDevice([Frame('ended', evidence((reconnect, '战斗断线'), (reconnect, '战斗已结束'),
                                                  (reconnect, '战斗已结束确认')))], 'ended', fake_clock)
    closed = []

    def recovery():
        try:
            yield CONTINUE
        finally:
            closed.append(True)

    pending = recovery()
    next(pending)
    tick = Tick(runtime, runtime.screenshot(), ExecutionContext('御灵'))
    tick.state['recovery'] = {'generator': pending}
    assert RecoveryGuard(Settings())(tick) is GuardResult.HANDLED
    assert closed and tick.state['battle_ended_offline']


@pytest.mark.parametrize('prerequisite', ['account_switch', 'soul_cleanup'])
@pytest.mark.parametrize('error_type', [ViewportRecoveryRequired, ResourceExhausted])
def test_worker_recovers_typed_errors_from_preflight_tasks(tmp_path, monkeypatch, prerequisite, error_type):
    from yys.console.config_store import save_raw_toml

    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    config = SAFE if prerequisite == 'account_switch' else PREEMPTIVE
    primary = []

    def register(app, settings, **_kw):
        def preflight(_tick):
            if error_type is ResourceExhausted:
                raise ResourceExhausted('stamina', 'stop')
            raise ViewportRecoveryRequired('3D 视口待处理')

        def solo(_tick):
            primary.append(True)
            return DONE

        return {prerequisite: (app.task(find_task(prerequisite).name, preflight, retries=0), SimpleNamespace()),
                'solo': (app.task(find_task('solo').name, solo), SimpleNamespace(settings=settings.solo))}

    service = build_service(tmp_path, monkeypatch, config=config, register=register)
    try:
        assert save_raw_toml(tmp_path / 'config.toml', config, confirmed=True)['saved']
        account_id = ''
        if prerequisite == 'account_switch':
            account_id = 'a'
            assert save_raw_toml(tmp_path / 'a.toml', SAFE, confirmed=True)['saved']
            service.update_device('d1', {'accounts': {'a': account('a')}, 'confirm_account_switch': True})
        service.enqueue('d1', task='solo', times=1, account_id=account_id)
        run(service)
        item, = service.get_queue('d1')
        assert item['status'] == 'failed' and not primary
        details = item['result']['details']
        if error_type is ResourceExhausted:
            assert details == {'resource_stop': 'stamina', 'resource_policy': 'stop'}
        else:
            assert details == {'classification': VIEWPORT_BLACK, 'manual_input_required': True}
    finally:
        service.close()


@pytest.mark.parametrize('task,key,role', [('组队战斗', 'team', {'role': 'leader'}), ('契灵', 'qiling', {'mode': 'leader'})])
def test_trusted_default_invitation_can_wait_for_a_slow_modal(task, key, role, fake_clock):
    marker = evidence(('team_auto_invite_dialog', 'guards_默认邀请'), ('team_create_dialog', '组队确认'))
    runtime = FakeDevice([Frame('ready'), Frame('prompt', marker, 'closing'),
                          Frame('closing', marker, after_captures=(5, 'room')), Frame('room')], 'ready', fake_clock)
    settings = Settings()
    team = replace(getattr(settings, key), **role, auto_invite=True, trusted_friends=('队友',))
    settings = replace(settings, **{key: team})

    def host(tick):
        if tick.image['frame'] == 'ready':
            tick.state['team_invited_nicknames'] = {'队友'}
            runtime.current = 'prompt'
            return CONTINUE
        assert tick.image['frame'] == 'room'
        return DONE

    with App.from_runtime(runtime) as app:
        register_guards(app, settings)
        app.task(task, host, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [frame for frame, _ in runtime.actions] == ['prompt']


@pytest.mark.parametrize('channel', ['auto', TENCENT])
def test_watchdog_rechecks_sdk_verification_after_the_first_frame(channel, fake_clock):
    base = Settings()
    settings = replace(base, device=replace(base.device, channel=channel))
    prompt = {id(locator('login', '腾讯登录验证')): {'text': '微信扫码登录'}}
    runtime = FakeDevice([Frame('unknown', after_captures=(2, 'verification')), Frame('verification', prompt)],
                         'unknown', fake_clock)
    guard, context = RecoveryGuard(settings), ExecutionContext('任务运行中')
    for _ in range(2):
        assert guard(Tick(runtime, runtime.screenshot(), context)) is GuardResult.IGNORE
    with pytest.raises(LoginVerificationRequired) as caught:
        guard(Tick(runtime, runtime.screenshot(), context))
    assert caught.value.qr and not runtime.actions


@pytest.mark.parametrize('entry', ['disconnect', 'login'])
def test_maintenance_probe_waits_for_online_reconnect_beyond_five_seconds(entry, monkeypatch):
    frames = [Frame('disconnect', evidence(DISCONNECT), 'loading'), Frame('login', evidence(LOGIN), 'loading'),
              Frame('loading', after_captures=(18, 'home')), Frame('home', evidence(HOME))]
    runtime = FakeDevice(frames, entry)
    elapsed = [0.0]

    def delay(seconds):
        elapsed[0] += seconds

    monkeypatch.setattr(maintenance, 'monotonic', lambda: elapsed[0])
    assert maintenance.probe(runtime, Settings(), lambda: at(16, 0, 10), delay=delay) == (True, None)
    assert elapsed[0] > maintenance.ONLINE_PROBE_SECONDS
    assert [frame for frame, _ in runtime.actions] == [entry] and runtime.scene_captures == 2


def test_maintenance_can_cold_start_after_an_earlier_disconnect_disappears(monkeypatch):
    settings = Settings()
    settings = replace(settings, device=replace(settings.device, package='offline.game'))
    runtime = FakeDevice([Frame('disconnect', evidence(DISCONNECT), 'loading'), Frame('loading'),
                          Frame('home', evidence(HOME))], 'disconnect')

    def start_app(package):
        runtime.current = 'home'
        return runtime.job('start_app', package)

    runtime.controller.post_start_app = start_app
    assert maintenance.probe(runtime, settings, lambda: at(16, 0, 10), delay=lambda _: None,
                             restart_grace_seconds=5) == (True, None)
    assert [frame for frame, _ in runtime.actions] == ['disconnect', 'stop_app', 'start_app']


@pytest.mark.parametrize('problem', ['missing_account', 'unapproved_config'])
def test_maintenance_probe_fails_static_validation_once(tmp_path, monkeypatch, problem):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    config = tmp_path / 'config.toml'
    config.write_text(SAFE, encoding='utf-8')
    attempts = []
    service = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: at(9, 0),
                             app_builder=lambda **_: attempts.append(True), discovery_runner=lambda *_a, **_kw: None)
    try:
        service.add_device({'id': 'd1', 'serial': 'fake'})
        service.enqueue('d1', task='solo', times=4)
        item = service._pop_next_pending('d1')
        item.status, item.game_maintenance = 'maintenance_wait', maintenance.record(at(7, 35), regular=True)
        item.completed, item.resume_checkpoint = 2, {'completed': 2, 'battles': 2, 'target': 4}
        if problem == 'missing_account':
            item.account_id = 'deleted'
        else:
            config.write_text(PREEMPTIVE, encoding='utf-8')
        service._handle_item_finished('d1', item)
        service.scheduler.tick()
        service.pool.get('d1').join(5)
        service.scheduler.tick()
        outcome, = service.get_queue('d1')
        assert outcome['status'] == 'failed' and outcome['game_maintenance'] is None
        assert outcome['completed'] == 2 and not attempts
        assert ('已移除' if problem == 'missing_account' else '明确确认') in outcome['error']
    finally:
        service.close()
