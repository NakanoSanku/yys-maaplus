"""Offline calendar-to-worker arbitration with fake clocks, devices and isolated leases."""
from datetime import timedelta
from threading import Event

from maaplus import App
import pytest

from yys import bootstrap
from yys.console import arbitration
from yys.console.service import ConsoleService
from yys.guards import register_guards
from yys.navigation import create_navigator
from yys.tasks import ALL_TASKS, CUT_IN_CANDIDATES
from yys.ui import locator
from tests.fakes import FakeDevice, Frame, evidence
from tests.test_game_maintenance import at, verified_soul_device


def test_every_arbitration_and_cut_in_key_matches_a_registered_task():
    registered = {spec.key for spec in ALL_TASKS}
    scheduled = set().union(*arbitration.TIERS.values(), CUT_IN_CANDIDATES)
    assert not scheduled - registered, scheduled - registered
    assert arbitration.tier('kirin') == 1


def test_deadlines_cross_midnight_and_preserve_tighter_of_two_bounds():
    due = at(23, 55)
    assert arbitration.deadline(due, '00:10', None) == at(0, 10, 10).isoformat()
    assert arbitration.deadline(due, '00:10', 3) == at(23, 58).isoformat()
    for args in ((True, '', None), (1, '24:00', None), (4, '', 0), (1, '', 30, -1)):
        with pytest.raises(ValueError):
            arbitration.validate(*args)


def test_saved_rule_distinguishes_default_priority_from_an_explicit_equal_priority(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    svc = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: at(18, 0), discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd', 'serial': 'fake'})
        fields = {'device_id': 'd', 'target_key': 'mail', 'kind': 'once', 'run_at': at(19, 0).isoformat()}
        rule = svc.upsert_schedule(fields)
        assert rule['priority'] == 3 and rule['priority_is_default']
        fields['id'] = rule['id']
        explicit = svc.upsert_schedule({**fields, 'priority': 3})
        assert explicit['priority'] == 3 and not explicit['priority_is_default']
        restored = svc.upsert_schedule({**fields, 'priority': None})
        assert restored['priority_is_default'] and svc.scheduler.get_rule(rule['id']).to_dict(persisted=True)['priority'] is None
    finally:
        svc.close()


def test_earliest_deadline_then_account_rotation_and_expired_job_never_claimed(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    now = [at(18, 55)]
    svc = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: now[0], discovery_runner=lambda *a, **k: None)
    try:
        accounts = {key: {'name': key, 'login_id': key, 'channel': '官服', 'server': '区', 'role': key} for key in ('a', 'b')}
        svc.add_device({'id': 'dev', 'serial': 'fake', 'accounts': accounts, 'confirm_account_switch': True})
        for key, duration in [('a', 10), ('b', 1), ('a', 3), ('b', 10), ('a', 10)]:
            svc.enqueue('dev', task='mail', account_id=key, priority=2, deadline_minutes=duration)
        now[0] += timedelta(minutes=2)
        claimed = []
        for _ in range(4):
            row = svc._pop_next_pending('dev')
            claimed.append((row.account_id, row.deadline_at[11:16]))
            row.status, row.finished_at = 'done', now[0].isoformat()
            svc._handle_item_finished('dev', row)
        assert claimed == [('a','18:58'), ('b','19:05'), ('a','19:05'), ('a','19:05')]
        expired = svc.get_queue('dev')[1]
        assert expired['status'] == 'window_missed' and not expired['started_at']
    finally:
        svc.close()


def test_soft_drain_at_actual_round_boundary_runs_yinjie_then_all_100_soul_rounds(tmp_path, monkeypatch, fake_clock):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path / 'config.toml').write_text('[device]\nserial="fake"\ninterval_ms=0\n'
        '[guards]\nauto_login=false\nrestart_on_disconnect=false\n'
        '[solo]\nsoul_stage="悲鸣"\nbuffs=[]\nlock_team=false\npreset_enabled=false\n', encoding='utf8')
    now = [at(18, 55)]
    first = verified_soul_device(3, fake_clock)
    entered, release = Event(), Event()
    original_capture = first.screenshot

    def capture():
        if first.current == 'battle1':
            entered.set()
            assert release.wait(8)
        return original_capture()

    first.screenshot = capture
    prompt = evidence(('yinjie_challenge','起始轮次确定'), ('yinjie_challenge','标题'),
                      ('yinjie_challenge','关闭'), ('yinjie_challenge','队伍预设')) | {
        id(locator('yinjie_challenge','开始轮数')): {'text': '36'},
        id(locator('yinjie_challenge','起始轮次提示')): {'text':'是否要从36轮战斗开始进行挑战？'}}
    yinjie = FakeDevice([Frame('confirm', prompt, 'room'),
        Frame('room', evidence(('team_room','协战队伍'), ('team_room','阴界目标'), ('team_room','第一队友空位'),
                               ('team_room','第二队友空位'), ('team_room','组队挑战新版')), 'battle'),
        Frame('battle', evidence(('battle','准备_检测在战斗场景')), after_captures=(4,'settlement')),
        Frame('settlement', evidence(('yinjie_result','邮件发送提示')), 'map'),
        Frame('map', evidence(('yinjie_map','标题'), ('yinjie_map','阴界之门入口')))], 'confirm', fake_clock)
    resumed = verified_soul_device(98, fake_clock, start='map')
    resumed.max_captures = 5000
    devices = iter([first, yinjie, resumed])
    starts = []

    def build(**kw):
        fake = next(devices)
        starts.append((now[0].strftime('%H:%M'), fake))
        app = App.from_runtime(fake, navigator=create_navigator(kw['settings']), trace=kw['trace'])
        register_guards(app, kw['settings'])
        return app

    svc = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: now[0], app_builder=build,
                         discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id':'dev','serial':'fake'})
        svc.save_config(device_id='dev', raw_toml=(tmp_path / 'config.toml').read_text(encoding='utf8')
                        + '[yinjie]\npreset_enabled=true\npreset="寮活/阴界"\n', confirmed=True)
        original = svc.enqueue('dev', task='solo', times=100)
        rule = svc.upsert_schedule({'device_id': 'dev', 'target_key': 'yinjie', 'kind': 'once', 'cut_in': False,
                                    'run_at': at(19, 0).isoformat(), 'options': {'team_preset':'寮活/阴界'},
                                    'window_end_hhmm':'19:40'})
        svc.start_device('dev')
        assert entered.wait(8)
        now[0] = at(18, 57)
        assert svc.scheduler.tick() == []
        assert svc.get_queue('dev')[0]['status'] == 'running'
        release.set()
        svc.pool.get('dev').join(8)
        head, = svc.get_queue('dev')
        assert (head['id'], head['status'], head['completed']) == (original['id'], 'pending', 2), head
        assert head['drained_for'].startswith(rule['id']) and not first.current == 'prepare2'
        with bootstrap.device_lease('fake'):
            pass
        now[0] = at(19, 0)
        assert svc.scheduler.tick() == [rule['id']]
        svc.pool.get('dev').join(20)
        rows = {r['task']: r for r in svc.get_queue('dev')}
        assert rows['yinjie']['status'] == 'done' and rows['yinjie']['result']['details']['battle_returned'], rows
        assert (rows['solo']['status'], rows['solo']['completed'], rows['solo']['progress_target']) == ('done', 100, 100)
        assert starts == [('18:55', first), ('19:00', yinjie), ('19:00', resumed)]
        assert yinjie.current == 'map'
        assert [key for key, _ in resumed.actions[:5]] == ['map', 'guild', 'home', 'explore', 'picker']
        assert sum(scene.startswith('challenge') for scene, _ in resumed.actions) == 98
    finally:
        release.set()
        svc.close()
