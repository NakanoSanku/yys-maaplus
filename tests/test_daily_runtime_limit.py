from dataclasses import replace
from datetime import timedelta

from maaplus import App

from yys import bootstrap
from yys.accounts import AccountConfig
from yys.console.models import DeviceConfig
from yys.console.runtime_limits import RuntimeLimits
from yys.console.service import ConsoleService
from yys.guards import register_guards
from yys.navigation import create_navigator
from tests.test_battle import solo_device
from tests.test_game_maintenance import at


def test_limits_apply_per_device_and_account_and_split_at_game_day_reset(tmp_path):
    now = [at(5, 57)]
    a = AccountConfig('a', 'A', 'channel', 'login','server','role', daily_runtime_limit_minutes=2)
    dev = DeviceConfig('d', '设备', 'fake', accounts={'a': a, 'b': replace(a, id='b', daily_runtime_limit_minutes=0)},
                       daily_runtime_limit_minutes=3)
    ledger = RuntimeLimits(tmp_path, lambda: now[0])
    ledger.start(dev, 'a')
    now[0] += timedelta(minutes=2)
    assert ledger.blocked_until(dev, 'a') == at(6, 0).timestamp()
    assert ledger.blocked_until(dev, 'b') == 0
    ledger.stop('d')
    ledger = RuntimeLimits(tmp_path, lambda: now[0])
    ledger.start(dev, 'b')
    now[0] += timedelta(seconds=59)
    assert ledger.blocked_until(dev, 'b') == 0
    now[0] += timedelta(seconds=31)
    assert ledger.blocked_until(dev, 'a') == 0
    ledger.stop('d')
    assert ledger.spent['2026-12-08']['d']['device'] == 180
    assert ledger.spent['2026-12-09']['d']['device'] == 30


def test_time_limit_releases_lease_without_running_a_dependent_plan_step(tmp_path, monkeypatch):
    from tests.test_accounts import account
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    now = [at(18, 0)]
    svc = ConsoleService(tmp_path, clock=lambda: now[0], start_scheduler=False, discovery_runner=lambda *a, **k: None)
    try:
        accounts = {key: account(key) for key in ('a', 'b')}
        accounts['a']['daily_runtime_limit_minutes'] = 1
        svc.add_device({'id': 'd', 'serial': 'fake', 'accounts': accounts, 'confirm_account_switch': True})
        svc.runtime_limits.start(svc._devices['d'], 'a')
        now[0] += timedelta(minutes=1)
        svc.runtime_limits.stop('d')
        preset = svc.save_preset('按序执行', [{'task': 'mail', 'account_id': 'a'}, {'task': 'mail', 'account_id': 'b'}])
        svc.apply_preset('d', preset['id'])
        independent = svc.enqueue('d', task='mail', account_id='b')
        ready = svc._pop_next_pending('d')
        assert ready.id == independent['id']
        ready.status, ready.finished_at = 'done', now[0].isoformat()
        svc._handle_item_finished('d', ready)
        assert svc._pop_next_pending('d') is None and svc._pending_delay('d') is None
        now[0] = at(6, 0, 10)
        ready = svc._pop_next_pending('d')
        assert ready.account_id == 'a' and ready.plan_index == 0
    finally:
        svc.close()


def test_runtime_cap_stops_at_soul_settlement_releases_lease_and_persists(tmp_path, monkeypatch, fake_clock):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path/'config.toml').write_text('[device]\nserial="fake"\ninterval_ms=0\n[guards]\nauto_login=false\n'
        'restart_on_disconnect=false\n[solo]\nbuffs=[]\npreset_enabled=false\nlock_team=false\n', encoding='utf8')
    now = [at(20, 0)]
    first = solo_device(2, fake_clock)
    second = solo_device(1, fake_clock)
    previous = first.screenshot

    def capture():
        if first.current == 'battle0':
            now[0] = at(20, 1)
        return previous()

    first.screenshot = capture
    devices = iter([first, second])
    def build(**kw):
        fake = next(devices)
        app = App.from_runtime(fake, navigator=create_navigator(kw['settings']), trace=kw['trace'])
        register_guards(app, kw['settings'])
        return app

    def service():
        return ConsoleService(tmp_path, clock=lambda: now[0], start_scheduler=False, app_builder=build,
                              discovery_runner=lambda *a, **k: None)

    svc = service()
    try:
        svc.add_device({'id': 'd', 'serial': 'fake', 'daily_runtime_limit_minutes': 1})
        original = svc.enqueue('d', task='solo', times=2)
        svc.start_device('d')
        svc.pool.get('d').join(5)
        held, = svc.get_queue('d')
        assert (held['status'], held['id'], held['completed']) == ('pending', original['id'], 1), held
        assert held['runtime_hold_until'] == at(6, 0, 10).timestamp()
        assert not held['drained_for']
        with bootstrap.device_lease('fake'):
            pass
    finally:
        svc.close()
    svc = service()
    try:
        svc.scheduler.tick()
        assert not second.captures
        now[0] = at(6, 0, 10)
        svc.scheduler.tick()
        svc.pool.get('d').join(5)
        row, = svc.get_queue('d')
        assert (row['id'], row['completed'], row['status']) == (original['id'], 2, 'done')
        assert [key for key, _ in second.actions if key.startswith('challenge')] == ['challenge0']
    finally:
        svc.close()
