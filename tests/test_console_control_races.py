"""Real MaaPlus lifecycle with fake runtimes and deliberately blocked safe points."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import threading
from types import SimpleNamespace
import pytest
from maaplus import App, TaskResult, GuardResult
from yys import bootstrap
from yys.console import worker as worker_module
from yys.console.service import ConsoleService, QueueEditConflict
from yys.console.models import ScheduleRule, read_json, write_json
from yys.diagnostics import ManualResumeCheck
from yys.handlers.common import HandlerResult, Status
from tests.test_console_worker_logs import _FakeRuntime, _wait_until


SAFE = '[device]\nserial="fake"\ninterval_ms=0\n[guards]\nauto_login=false\nrestart_on_disconnect=false\n'


def build_service(tmp_path, monkeypatch, *, builder=None, register=None, runner=None, config=SAFE):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(config, encoding='utf-8')
    if register:
        monkeypatch.setattr(worker_module, 'register_tasks', register)
    svc = ConsoleService(tmp_path, start_scheduler=False,
                         discovery_runner=runner or (lambda *a, **kw: None),
                         app_builder=builder or (lambda **kw: App.from_runtime(_FakeRuntime(), trace=kw['trace'])))
    svc.add_device({'id': 'd1', 'serial': 'fake'})
    return svc


@pytest.mark.parametrize('control', ['pause', 'stop', 'resume'])
def test_startup_control_is_not_lost_by_scheduler_initialization(tmp_path, monkeypatch, control):
    building, release, ticked = threading.Event(), threading.Event(), threading.Event()
    def builder(**kwargs):
        building.set()
        assert release.wait(3)
        return App.from_runtime(_FakeRuntime(), trace=kwargs['trace'])
    def register(app, settings, overrides=None):
        def tick(_tick):
            ticked.set()
            return TaskResult.CONTINUE
        return {'solo': (app.task('solo', tick), SimpleNamespace(completed=0))}
    svc = build_service(tmp_path, monkeypatch, builder=builder, register=register)
    try:
        svc.enqueue('d1', task='solo', times=1)
        svc.enqueue('d1', task='solo', times=1)
        svc.start_device('d1')
        assert building.wait(3)
        getattr(svc, f'{"pause" if control == "resume" else control}_device')('d1')
        release.set()
        if control in ('pause', 'resume'):
            assert _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'paused')
            assert not ticked.is_set()
            if control == 'resume':
                svc.resume_device('d1')
                assert ticked.wait(3)
            svc.stop_device('d1', wait=True)
        else:
            svc.pool.get('d1').join(3)
        assert ticked.is_set() is (control == 'resume')
        assert [q['status'] for q in svc.get_queue('d1')] == ['cancelled', 'pending']
        assert svc.pool.get('d1').status_snapshot()['state'] == 'idle'
    finally:
        release.set()
        svc.close()


def test_concurrent_double_start_and_close_while_running(tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    executions = []
    def register(app, settings, overrides=None):
        def tick(_tick):
            executions.append(threading.get_ident())
            entered.set()
            assert release.wait(3)
            return TaskResult.CONTINUE
        return {'solo': (app.task('solo', tick), SimpleNamespace(completed=0))}
    svc = build_service(tmp_path, monkeypatch, register=register)
    svc.enqueue('d1', task='solo', times=1)
    worker = svc.pool.get('d1')
    try:
        with ThreadPoolExecutor(max_workers=8) as executor:
            outcomes = list(executor.map(lambda _: worker.start(), range(8)))
        assert outcomes.count(True) == 1
        assert entered.wait(3)
        with pytest.raises(ValueError, match='停止'):
            svc.update_device('d1', {'serial': 'different'})
        with ThreadPoolExecutor(max_workers=1) as executor:
            closing = executor.submit(svc.close)
            assert _wait_until(lambda: worker.status_snapshot()['state'] == 'stopping')
            assert not closing.done()
            release.set()
            closing.result(timeout=3)
        assert len(executions) == 1
        assert svc.get_queue('d1')[0]['status'] == 'cancelled'
        assert worker.status_snapshot()['state'] == 'idle'
        with pytest.raises(RuntimeError, match='closed'):
            worker.start()
    finally:
        release.set()
        svc.close()


def test_dismiss_manual_queue_hold_persists_and_leaves_waiting_items_idle(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from yys.console.api import create_app

    svc = build_service(tmp_path, monkeypatch)
    try:
        svc.enqueue('d1', task='mail')
        with svc._lock:
            svc._manual_holds['d1'] = {'run_id': 'current', 'task_name': '庭院事务', 'reason': '需要选择'}
            svc._save_queues_locked()
        path = '/api/devices/d1/manual-hold/dismiss'
        with TestClient(create_app(svc)) as client:
            assert client.post(path, json={'manual_run_id': 'older'}).status_code == 409
            assert client.post(path, json={'manual_run_id': 'current'}).json() == {'ok': True}
            assert client.post(path, json={'manual_run_id': 'current'}).status_code == 409
        device = svc.list_devices()[0]
        assert device['manual_hold'] is None and device['worker']['state'] == 'idle'
        assert svc.get_queue('d1')[0]['status'] == 'pending'
        assert read_json(tmp_path / '.maaplus/console/queues.json', {})['manual_holds'] == {}
    finally:
        svc.close()


def test_manual_queue_hold_survives_old_queue_migration_and_only_releases_for_its_own_run(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from yys.console.api import create_app

    builds = []
    checks = iter((ManualResumeCheck('画面仍显示待处理的提示'), ManualResumeCheck()))

    @contextmanager
    def check_manual_resume(_worker):
        yield next(checks)

    monkeypatch.setattr(worker_module.DeviceWorker, 'check_manual_resume', check_manual_resume)

    def builder(**kwargs):
        builds.append(True)
        return App.from_runtime(_FakeRuntime(), trace=kwargs['trace'])

    def register(app, settings, overrides=None):
        result = HandlerResult(Status.SKIPPED, '请在游戏内处理后继续', {'manual_input_required': True})
        return {
            'bond': (app.task('一键祝福吉闻', lambda _: TaskResult.DONE), SimpleNamespace(completed=0, result=result)),
            'mail': (app.task('一键领取邮箱奖励', lambda _: TaskResult.DONE), SimpleNamespace(completed=1)),
            'foster': (app.task('寄养', lambda _: TaskResult.DONE), SimpleNamespace(completed=1)),
        }

    svc = build_service(tmp_path, monkeypatch, builder=builder, register=register)
    try:
        svc.enqueue('d1', task='bond', times=1)
        svc.start_device('d1')
        svc.pool.get('d1').join(3)
        hold = svc.list_devices()[0]['manual_hold']
        assert hold['run_id'] == svc.get_queue('d1')[0]['run_id'] and len(builds) == 1
        queue_path = tmp_path / '.maaplus/console/queues.json'
        saved = read_json(queue_path, {})
        assert saved.pop('manual_holds')['d1'] == hold
        write_json(queue_path, saved)  # Previous builds only left the hold indication on the task result.
    finally:
        svc.close()

    def reopen():
        return ConsoleService(tmp_path, start_scheduler=False, app_builder=builder,
                              discovery_runner=lambda *args, **kwargs: None)

    restored = reopen()
    try:
        assert restored.list_devices()[0]['manual_hold'] == hold
        assert restored.clear_queue('d1', only_finished=True) == []
    finally:
        restored.close()

    restored = reopen()
    try:
        restored._handle_schedule_trigger(ScheduleRule(id='r1', name='邮箱', device_id='d1', target_key='mail'), 'schedule-1')
        restored._handle_schedule_trigger(ScheduleRule(id='foster', name='寄养', device_id='d1', target_key='foster',
                                                       times=1, options={}, cut_in=True), 'foster-1')
        assert restored.start_all() == []
        assert restored.list_devices()[0]['manual_hold'] == hold and len(builds) == 1
        assert [item['status'] for item in restored.get_queue('d1')] == ['pending', 'pending']
        with TestClient(create_app(restored, owns_service=False), base_url='http://127.0.0.1:8765') as client:
            start_url = '/api/devices/d1/start'
            assert client.post(start_url).json()['state'] == 'idle'
            assert client.post(start_url, json={'manual_run_id': 'an-earlier-run'}).status_code == 409
            assert restored.list_devices()[0]['manual_hold'] == hold
            still_open = client.post(start_url, json={'manual_run_id': hold['run_id']})
            assert still_open.status_code == 409 and '画面仍显示' in still_open.json()['detail']
            assert restored.list_devices()[0]['manual_hold'] == hold and len(builds) == 1
            assert client.post(start_url, json={'manual_run_id': hold['run_id']}).status_code == 200
            restored.pool.get('d1').join(3)
            assert client.post(start_url, json={'manual_run_id': hold['run_id']}).status_code == 409
        assert restored.list_devices()[0]['manual_hold'] is None
        assert [(item['task'], item['status']) for item in restored.get_queue('d1')] == [('foster', 'done'), ('mail', 'done')]
        assert read_json(queue_path, {})['manual_holds'] == {}
    finally:
        restored.close()


def test_manual_screen_check_allows_other_devices_and_rejects_a_changed_target(tmp_path, monkeypatch):
    reading, resume = threading.Event(), threading.Event()

    @contextmanager
    def check_manual_resume(_worker):
        reading.set()
        assert resume.wait(3)
        yield ManualResumeCheck('异步核对仍显示待处理的提示')

    def register(app, settings, overrides=None):
        return {'mail': (app.task('一键领取邮箱奖励', lambda _: TaskResult.DONE), SimpleNamespace(completed=1))}

    monkeypatch.setattr(worker_module.DeviceWorker, 'check_manual_resume', check_manual_resume)
    svc = build_service(tmp_path, monkeypatch, register=register)
    try:
        svc.enqueue('d1', task='bond', times=1)
        item = svc._pop_next_pending('d1')
        item.status, item.result = 'skipped', HandlerResult(Status.SKIPPED, '请在游戏内处理', {'manual_input_required': True}).json()
        svc._handle_item_finished('d1', item)
        svc.enqueue('d1', task='mail', times=1)
        svc.add_device({'id': 'd2', 'serial': 'fake-other'})
        svc.enqueue('d2', task='mail', times=1)

        with ThreadPoolExecutor(max_workers=1) as pool:
            continuation = pool.submit(svc.start_device, 'd1', manual_run_id=item.run_id)
            try:
                assert reading.wait(3)
                assert svc.start_all() == ['d2']
                svc.pool.get('d2').join(2)
                assert svc.get_queue('d2')[0]['status'] == 'done'
                svc.update_device('d1', {'serial': 'changed-while-reading'})
            finally:
                resume.set()
            with pytest.raises(QueueEditConflict, match='设备配置已更新'):
                continuation.result(timeout=3)

        assert svc.list_devices()[0]['manual_hold']['run_id'] == item.run_id
        assert svc.get_queue('d1')[-1]['status'] == 'pending'
    finally:
        svc.close()


def test_guards_are_inside_capture_and_pause_safe_point(tmp_path, monkeypatch):
    entered, release, ticked = threading.Event(), threading.Event(), threading.Event()
    def builder(**kwargs):
        app = App.from_runtime(_FakeRuntime(), trace=kwargs['trace'])
        def guard(_tick):
            entered.set()
            assert release.wait(3)
            return GuardResult.HANDLED
        app.guard('blocked guard', guard)
        return app
    def register(app, settings, overrides=None):
        def tick(_tick):
            ticked.set()
            return TaskResult.DONE
        return {'solo': (app.task('solo', tick), SimpleNamespace(completed=0))}
    svc = build_service(tmp_path, monkeypatch, builder=builder, register=register)
    try:
        svc.enqueue('d1', task='solo', times=1)
        svc.start_device('d1')
        assert entered.wait(3)
        assert svc.capture_screenshot('d1')['reason'] == 'tick_busy'
        assert svc.pause_device('d1')['state'] == 'pausing'
        release.set()
        assert _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'paused')
        assert not ticked.is_set()
        svc.stop_device('d1', wait=True)
        assert svc.get_queue('d1')[0]['status'] == 'cancelled'
    finally:
        release.set()
        svc.close()


def test_forged_alias_identity_cannot_bypass_cli_or_console_lease(tmp_path, monkeypatch):
    builds = []
    svc = build_service(tmp_path, monkeypatch,
                        builder=lambda **kw: builds.append(kw),
                        runner=lambda *a, **kw: SimpleNamespace(returncode=0, stdout='hardware'))
    try:
        svc.update_device('d1', {'identity': 'forged'})
        svc.enqueue('d1', task='solo', times=1)
        # Same lease used by bootstrap.create_app(), the CLI entry point.
        with bootstrap.device_lease('hardware'):
            svc.start_device('d1')
            svc.pool.get('d1').join(3)
            assert svc.pool.get('d1').status_snapshot()['state'] == 'error'
        assert builds == []
        assert svc.get_queue('d1')[0]['status'] == 'pending'
    finally:
        svc.close()


def test_risky_task_cannot_build_app_without_confirmation_even_with_safe_mode_off(tmp_path, monkeypatch):
    builds = []
    svc = build_service(tmp_path, monkeypatch, builder=lambda **kw: builds.append(kw))
    try:
        svc.enqueue('d1', task='ultra', times=1)
        svc.start_device('d1')
        svc.pool.get('d1').join(3)
        assert builds == []
        item = svc.get_queue('d1')[0]
        assert item['status'] == 'failed'
        assert 'confirmation required' in item['error']
    finally:
        svc.close()


# 一键日常 / 一键绘卷 are plans now: see tests/test_console_plans.py.


def test_skip_before_task_claim_does_not_disappear(tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    svc = build_service(tmp_path, monkeypatch)
    def identity(_device):
        entered.set()
        assert release.wait(3)
        return 'fake'
    svc.pool.get('d1')._identity_resolver = identity
    try:
        svc.enqueue('d1', task='solo', times=1)
        svc.start_device('d1')
        assert entered.wait(3)
        assert svc.skip_device('d1')['mode'] == 'pending'
        release.set()
        svc.pool.get('d1').join(3)
        assert svc.get_queue('d1')[0]['status'] == 'skipped'
    finally:
        release.set()
        svc.close()
