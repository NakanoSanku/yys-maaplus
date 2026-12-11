"""Offline service, schedule and game guard replay with an isolated device lease."""
from dataclasses import replace
from datetime import datetime

from maaplus import App

from yys import bootstrap, game_maintenance as maintenance
from yys.console.service import ConsoleService
from yys.guards import register_guards
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.ui import locator
from yys.ui.screens.common.login import AccountSwitchUI
from yys.ui.screens.common.server_disconnected_dialog import MaintenanceDialogUI
from tests.fakes import FakeDevice, Frame, evidence
from tests.test_battle import solo_device


def at(hour, minute, day=9):
    return datetime(2026, 12, day, hour, minute, tzinfo=maintenance.CHINA)


def verified_soul_device(count, clock, *, start='challenge0'):
    device = solo_device(count, clock)
    title = evidence(('soul_selection', '御魂页标题'))
    stage = title | evidence(('solo_challenge', '八岐大蛇已选')) | {
        id(locator('solo_challenge', '御魂层数列表')): {'box': (129, 318, 76, 34), 'text': '悲鸣'},
        id(locator('solo_challenge', '选中层数色带')): (193, 318, 25, 25)}
    for frame in device.frames.values():
        if frame.name.startswith('challenge') or frame.name == 'end':
            frame.hits.update(stage)
    device.frames.update({
        'map': Frame('map', evidence(('yinjie_map', '标题'), ('yinjie_map', '返回')), 'guild'),
        'guild': Frame('guild', evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回')), 'home'),
        'home': Frame('home', evidence(('庭院灯笼', '加成'), ('庭院灯笼', '庭院灯笼')), 'explore'),
        'explore': Frame('explore', evidence(('加成管理', '探索主界面加成'), ('业原火', '御魂入口')), 'picker'),
        'picker': Frame('picker', title | evidence(('soul_selection', '御魂选择界面')), 'challenge0'),
    })
    device.current = start
    return device


def test_weekly_notice_and_explicit_extension_use_game_time_and_bounded_backoff():
    assert maintenance.within_regular(at(7, 35).astimezone())
    assert not maintenance.within_regular(at(9, 0))
    assert maintenance.record(at(8, 0, 10), '下周例行维护公告') is None
    assert maintenance.record(at(8, 0, 10), '服务器将于明日停服维护') is None
    regular = maintenance.record(at(7, 35), regular=True)
    assert regular['next_probe_at'] == at(8, 58).isoformat()
    first = maintenance.retry(regular, at(8, 58))
    assert first['next_probe_at'] == at(9, 0).isoformat()
    second = maintenance.retry(first, at(9, 0))
    assert second['next_probe_at'] == at(9, 5).isoformat()
    extended = maintenance.record(at(9, 5), '服务器正在维护，预计开服时间 10：30')
    second = maintenance.retry(second, at(9, 5), extended)
    assert (second['next_probe_at'], second['expected_at']) == (at(10, 28).isoformat(), at(10, 30).isoformat())
    midnight = maintenance.record(at(23, 50), '游戏服务器维护中，预计 00:25 开服')
    assert midnight['expected_at'] == at(0, 25, 10).isoformat()


def test_probe_requires_two_fresh_courtyard_frames_and_limits_inputs():
    empty = FakeDevice([Frame('unknown')], 'unknown')
    assert maintenance.probe(empty, Settings(), lambda: at(9, 0), delay=lambda _: None) == (False, None)
    assert 12 <= empty.captures <= 15 and not empty.actions
    dialog = evidence(('server_disconnected_dialog', '断开游戏服务器'))
    home = evidence(('courtyard', '庭院灯笼_加成'))
    device = FakeDevice([Frame('disconnect', dialog, 'login'),
        Frame('login', evidence(('login', '监听游戏异常_游戏登录界面')), 'home'), Frame('home', home)], 'disconnect')
    assert maintenance.probe(device, Settings(), lambda: at(9, 0), delay=lambda _: None) == (True, None)
    assert [action for action, _ in device.actions] == ['disconnect', 'login']
    assert device.scene_captures == 2
    blocked = FakeDevice([Frame('modal', home | dialog)], 'modal')
    assert maintenance.probe(blocked, Settings(), lambda: at(9, 0), delay=lambda _: None) == (False, None)


def test_login_overlay_defers_even_while_checking_the_bound_character():
    import pytest
    from maaplus import ExecutionContext, Tick
    from yys.guards import RecoveryGuard
    from yys.ui.screens.common.server_disconnected_dialog import MaintenanceDialogUI

    hits = evidence(('login', '监听游戏异常_游戏登录界面')) | {id(MaintenanceDialogUI.维护提示): {'text': '服务器正在维护'}}
    device = FakeDevice([Frame('login', hits)], 'login')
    tick = Tick(device, device.screenshot(), ExecutionContext('切换账号'))
    with maintenance.supervising(lambda: at(16, 0, 10)), pytest.raises(maintenance.MaintenanceDetected):
        RecoveryGuard(Settings())(tick)
    assert not device.actions


def test_probe_leaves_extended_maintenance_untouched_and_restarts_only_the_configured_app():
    cfg = Settings()
    cfg = replace(cfg, device=replace(cfg.device, package='fake.game'))
    wait = {id(MaintenanceDialogUI.维护提示): {'text': '游戏服务器维护中'},
            id(MaintenanceDialogUI.开服时间): {'text':'预计 09:45 开服'}}
    dev = FakeDevice([Frame('wait', wait)], 'wait')
    ready, current = maintenance.probe(dev, cfg, lambda: at(9, 0), delay=lambda _: None)
    assert not ready and current['expected_at'] == at(9, 45).isoformat() and not dev.actions
    offline = FakeDevice([Frame('lost', evidence(('监听游戏异常','断开游戏服务器')))], 'lost')
    assert maintenance.probe(offline, cfg, lambda: at(9, 0), delay=lambda _: None) == (False, None)
    assert [name for name, _ in offline.actions] == ['lost', 'stop_app', 'start_app', 'lost']
    resolved = FakeDevice([Frame('lost', evidence(('监听游戏异常', '断开游戏服务器')))], 'lost')
    resolved.game_package = 'fake.resolved.game'
    maintenance.probe(resolved, Settings(), lambda: at(9, 0), delay=lambda _: None)
    assert resolved.actions[1:3] == [('stop_app', resolved.game_package), ('start_app', resolved.game_package)]


def _after_cold_start(frames):
    cfg = Settings()
    cfg = replace(cfg, device=replace(cfg.device, package='fake.game'))
    lost = Frame('lost', evidence(('server_disconnected_dialog', '断开游戏服务器')))
    device = FakeDevice([lost, *frames], lost.name)
    original = device.job

    def job(name, package):
        result = original(name, package)
        if name == 'start_app':
            device.current, device.scene_captures = frames[0].name, 0
        return result

    device.job = job
    return device, cfg


def test_probe_waits_through_cold_loading_and_dismisses_overlays_before_healthy_courtyard(monkeypatch):
    login = evidence(('login', '监听游戏异常_游戏登录界面'))
    home = evidence(('courtyard', '庭院灯笼_加成'))
    device, cfg = _after_cold_start([
        Frame('logo', after_captures=(12, 'loading-login')),
        Frame('loading-login', login | evidence(('network_dialog', '监听游戏异常_正在连接')),
              after_captures=(2, 'sdk-login')),
        Frame('sdk-login', login | {id(AccountSwitchUI.面板标题): {'text': '选择登录方式'}},
              after_captures=(2, 'login')),
        Frame('login', login, 'promotion'),
        Frame('promotion', home | evidence(('skin_promotion', 'skin_promotion'),
              ('skin_promotion', 'skin_promotion_close')), 'chat'),
        Frame('chat', home | evidence(('chat_panel', '送信'), ('chat_panel', '收起')), 'false-home'),
        Frame('false-home', home, after_captures=(1, 'dark-home')),
        Frame('dark-home', home, after_captures=(2, 'home')),
        Frame('home', home),
    ])
    elapsed = [0.0]
    capture = device.screenshot

    def screenshot():
        image = capture()
        if image['frame'] != 'lost':
            elapsed[0] += 1
        return image

    def delay(seconds):
        elapsed[0] += seconds

    device.screenshot = screenshot
    monkeypatch.setattr(maintenance, 'monotonic', lambda: elapsed[0])
    monkeypatch.setattr(maintenance, 'dark_viewport', lambda frame: frame['frame'] == 'dark-home')
    assert maintenance.probe(device, cfg, lambda: at(9, 0), delay=delay) == (True, None)
    assert [action for action, _ in device.actions] == ['lost', 'stop_app', 'start_app', 'login', 'promotion', 'chat']
    assert elapsed[0] >= 24 and device.current == 'home' and device.scene_captures == 2


def test_probe_reports_a_new_notice_after_restart_without_dismissing_it():
    notice = {id(MaintenanceDialogUI.维护提示): {'text': '游戏服务器维护中'},
              id(MaintenanceDialogUI.开服时间): {'text': '开服时间 10:15'}}
    device, cfg = _after_cold_start([Frame('boot', after_captures=(12, 'maintaining')), Frame('maintaining', notice)])
    ready, latest = maintenance.probe(device, cfg, lambda: at(9, 0), delay=lambda _: None)
    assert not ready and latest['expected_at'] == at(10, 15).isoformat()
    assert [action for action, _ in device.actions] == ['lost', 'stop_app', 'start_app']
    assert device.scene_captures == 1


def test_probe_stops_during_restart_grace_in_one_short_sleep():
    device, cfg = _after_cold_start([Frame('boot')])
    stopped = False
    started_delays = []

    def delay(seconds):
        nonlocal stopped
        if device.current == 'boot':
            started_delays.append(seconds)
            stopped = True

    assert maintenance.probe(device, cfg, lambda: at(9, 0), delay=delay, stopping=lambda: stopped) == (False, None)
    assert len(started_delays) == 1 and started_delays[0] <= .025
    assert device.scene_captures == 1


def test_probe_never_clicks_through_third_party_login_or_overlays_without_approval():
    cfg = Settings()
    safe = replace(cfg, guards=replace(cfg.guards, auto_login=False))
    home = evidence(('courtyard', '庭院灯笼_加成'))
    promo = Frame('promotion', home | evidence(('skin_promotion', 'skin_promotion'),
                  ('skin_promotion', 'skin_promotion_close')), 'home')
    device = FakeDevice([promo, Frame('home', home)], promo.name)
    assert maintenance.probe(device, safe, lambda: at(9, 0), delay=lambda _: None) == (False, None)
    assert not device.actions


def test_future_probe_result_cannot_restart_a_device_stopped_during_maintenance(tmp_path, monkeypatch):
    from threading import Event
    from tests.test_console_control_races import SAFE

    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path / 'config.toml').write_text(SAFE, encoding='utf8')
    entered, release = Event(), Event()
    builds = []
    def build(**_):
        builds.append(1)
        return App.from_runtime(FakeDevice([Frame('home')], 'home'))

    def finishing(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return True, None

    monkeypatch.setattr(maintenance, 'probe', finishing)
    svc = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: at(9, 0), app_builder=build,
                         discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd', 'serial': 'fake'})
        svc.enqueue('d', task='mail')
        item = svc._pop_next_pending('d')
        item.status, item.game_maintenance = 'maintenance_wait', maintenance.record(at(7, 35), regular=True)
        svc._handle_item_finished('d', item)
        svc.scheduler.tick()
        assert entered.wait(5)
        svc.stop_device('d')
        release.set()
        svc.pool.get('d').join(5)
        svc.scheduler.tick()
        held, = svc.get_queue('d')
        assert held['status'] == 'maintenance_wait' and held['game_maintenance']['auto_resume'] is False
        assert svc._pop_next_pending('d') is None and len(builds) == 1
        with bootstrap.device_lease('fake'):
            pass
    finally:
        release.set()
        svc.close()


def test_maintenance_during_a_paid_fight_consults_the_original_plan_reservation(tmp_path, monkeypatch, fake_clock):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path / 'config.toml').write_text('[device]\nserial="fake"\ninterval_ms=0\n[guards]\nauto_login=false\n'
        'restart_on_disconnect=false\n[solo]\nsoul_stage="悲鸣"\nbuffs=[]\npreset_enabled=false\nlock_team=false\n', encoding='utf8')
    first = verified_soul_device(3, fake_clock)
    first.frames['battle1'].after_captures = (1, 'maintenance')
    first.frames['maintenance'] = Frame('maintenance', evidence(('监听游戏异常', '断开游戏服务器')))
    next_run = verified_soul_device(1, fake_clock, start='home')
    scripts = iter((first, FakeDevice([Frame('home', evidence(('庭院灯笼', '加成')))], 'home'), next_run))
    now = [at(7, 35)]

    def build(**kw):
        app = App.from_runtime(next(scripts), navigator=create_navigator(kw['settings']), trace=kw['trace'])
        register_guards(app, kw['settings'])
        return app

    svc = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: now[0], app_builder=build,
                         discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd', 'serial': 'fake'})
        preset = svc.save_preset('有限体力', [{'task': 'solo', 'times': 3, 'stamina_cost': 6}], max_stamina_budget=18)
        svc.apply_preset('d', preset['id'])
        svc.start_device('d')
        svc.pool.get('d').join(5)
        held, = svc.get_queue('d')
        check = held['resume_checkpoint']
        assert (check['completed'], check['battles'], check['target']) == (1, 2, 3)
        now[0] = at(9, 0)
        svc.scheduler.tick()
        svc.pool.get('d').join(5)
        finished, = svc.get_queue('d')
        assert (finished['status'], finished['completed'], finished['progress_target']) == ('skipped', 2, 3), finished
        assert finished['result']['details']['stamina_battles'] == 3
        assert [key for key, _ in next_run.actions if key.startswith('challenge')] == ['challenge0']
    finally:
        svc.close()


def test_soul_replay_keeps_the_same_head_holds_schedule_across_restart_and_resumes(tmp_path, monkeypatch, fake_clock):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    now = [at(7, 35)]
    config = ('[device]\nserial="fake"\ninterval_ms=0\n[guards]\nauto_login=false\nrestart_on_disconnect=false\n'
              '[solo]\nsoul_stage="悲鸣"\nbuffs=[]\npreset_enabled=false\nlock_team=false\n')
    (tmp_path / 'config.toml').write_text(config, encoding='utf8')

    first = verified_soul_device(5, fake_clock)
    first.frames['challenge2'].after_captures = (1, 'disconnect')
    first.frames['disconnect'] = Frame('disconnect', evidence(('监听游戏异常', '断开游戏服务器')))
    after = verified_soul_device(3, fake_clock, start='home')
    closed = FakeDevice([Frame('offline', evidence(('监听游戏异常', '断开游戏服务器')))], 'offline')
    reopened = FakeDevice([Frame('home', evidence(('courtyard', '庭院灯笼_加成')))], 'home')
    scripts = iter((first, closed, reopened, after))
    builds = []

    def build(**kw):
        dev = next(scripts)
        builds.append(dev)
        settings = kw['settings']
        app = App.from_runtime(dev, navigator=create_navigator(settings), trace=kw['trace'])
        register_guards(app, settings)
        return app

    def console():
        return ConsoleService(tmp_path, clock=lambda: now[0], start_scheduler=False,
                              discovery_runner=lambda *a, **k: None, app_builder=build)

    svc = console()
    try:
        svc.add_device({'id': 'device', 'serial': 'fake'})
        original = svc.enqueue('device', task='solo', times=5)
        rule = svc.upsert_schedule({'device_id': 'device', 'target_key': 'mail',
                                    'kind': 'once', 'run_at': at(8, 0).isoformat(), 'auto_start': False})
        svc.start_device('device')
        svc.pool.get('device').join(5)
        head, = svc.get_queue('device')
        assert (head['status'], head['id'], head['completed']) == ('maintenance_wait', original['id'], 2), head
        assert head['schedule_retry_attempt'] == 0 and not head['finished_at'] and not head['error']
        assert svc.list_devices()[0]['worker']['state'] == 'maintenance_wait'
        with bootstrap.device_lease('fake'):
            pass
        now[0] = at(8, 10)
        assert svc.scheduler.tick() == [] and len(svc.get_queue('device')) == 1
    finally:
        svc.close()


    svc = console()
    try:
        assert svc.scheduler.list_state()['missed'] == []
        assert svc.scheduler.get_rule(rule['id']).next_run_at == at(8, 0).isoformat()
        assert len(builds) == 1
        now[0] = at(8, 58)
        assert svc.scheduler.tick() == []
        svc.pool.get('device').join(6)
        head, = svc.get_queue('device')
        assert head['game_maintenance']['next_probe_at'] == at(9, 0).isoformat()
        assert not closed.actions
        now[0] = at(9, 0)
        svc.scheduler.tick()
        svc.pool.get('device').join(8)
        head = svc.get_queue('device')[0]
        assert (head['status'], head['completed'], head['progress_target']) == ('done', 5, 5), head
        assert head['id'] == original['id'] and len(builds) == 4
        assert sum(n.startswith('challenge') for n, _ in first.actions) == 2
        assert sum(n.startswith('challenge') for n, _ in after.actions) == 3
        assert [name for name, _ in after.actions[:3]] == ['home', 'explore', 'picker']
        svc.scheduler.tick()
        assert [q['task'] for q in svc.get_queue('device')] == ['solo', 'mail']
        assert not svc.scheduler.list_state()['missed']
    finally:
        svc.close()


def test_reopening_verifies_the_bound_character_before_dispatch(tmp_path, monkeypatch, fake_clock):
    from types import SimpleNamespace
    from maaplus import DONE
    from tests.test_accounts import AccountDevice, account
    from tests.test_console_control_races import SAFE
    from yys.console import worker
    from yys.handlers.account_switch import AccountSwitchHandler
    from yys.tasks import find_task
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path/'leases')
    (tmp_path/'b.toml').write_text(SAFE, encoding='utf8')
    device = AccountDevice(fake_clock)  # The server returns on the other registered character, A.
    called = []

    def build(**kw):
        return App.from_runtime(device, navigator=create_navigator(kw['settings']), trace=kw['trace'])

    def register(app, config, overrides=None):
        check = AccountSwitchHandler(config.account_switch, app.navigator)
        def mail(_):
            assert not device.account_verification_pending
            called.append(device.current)
            return DONE
        return {'account_switch': (app.task('切换账号', check), check),
                'mail': (app.task(find_task('mail').name, mail), SimpleNamespace(completed=1))}

    monkeypatch.setattr(worker, 'register_tasks', register)
    svc = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: at(9, 0), app_builder=build,
                         discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd', 'serial': 'fake', 'accounts': {'b': account('b')}, 'confirm_account_switch': True})
        svc.enqueue('d', task='mail', account_id='b')
        item = svc._pop_next_pending('d')
        item.status, item.game_maintenance = 'maintenance_wait', maintenance.record(at(7, 35), regular=True)
        item.resume_checkpoint = {'completed': 0}
        svc._handle_item_finished('d', item)
        svc.scheduler.tick()
        svc.pool.get('d').join(5)
        assert called == ['bhome']
        assert svc.get_queue('d')[0]['status'] == 'done'
    finally:
        svc.close()


def test_group_maintenance_releases_the_peer_and_requires_regroup_after_reopening(tmp_path, monkeypatch):
    from tests.test_console_control_races import SAFE
    from yys.console.squad import SquadMember
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path/'leases')
    (tmp_path/'config.toml').write_text(SAFE, encoding='utf8')
    home = FakeDevice([Frame('home', evidence(('courtyard','庭院灯笼_加成')))], 'home')
    svc = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: at(9, 0), discovery_runner=lambda *a, **k: None,
                         app_builder=lambda **kw: App.from_runtime(home))
    try:
        svc.add_device({'id':'d', 'serial':'fake'})
        svc.enqueue('d', task='team', times=2)
        coordinator = svc.pool.squads
        members = [SquadMember('d', '', '角色甲'), SquadMember('peer', '', '角色乙')]
        group = coordinator.create(members)
        item = svc._pop_next_pending('d')
        item.status, item.squad_id = 'maintenance_wait', group
        item.game_maintenance = maintenance.record(at(7, 35), regular=True)
        item.resume_checkpoint = {'completed': 0}
        svc._handle_item_finished('d', item)
        assert coordinator.state(group, 'peer')[0] == 'aborted'
        svc.scheduler.tick()
        svc.pool.get('d').join(5)
        dev = svc.list_devices()[0]
        assert dev['manual_hold']['waiting_to_start'] and '重新核对' in dev['manual_hold']['reason']
        assert dev['worker']['state'] == 'idle' and not home.actions
        assert svc.get_queue('d')[0]['id'] == item.id
    finally:
        svc.close()
