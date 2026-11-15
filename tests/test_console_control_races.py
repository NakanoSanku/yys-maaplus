"""Real MaaPlus lifecycle with fake runtimes and deliberately blocked safe points."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import threading
from types import SimpleNamespace
import pytest
from maaplus import App, TaskResult, GuardResult
from yys import bootstrap
from yys.console import worker as worker_module
from yys.console.service import ConsoleService
from yys.console.config_store import save_raw_toml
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
        with pytest.raises(ValueError, match='Stop'):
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


@pytest.mark.parametrize('task', ['daily', 'scroll'])
def test_composite_task_result_shape_and_counts(tmp_path, monkeypatch, task):
    config = SAFE + '[daily]\norder=["mail"]\n[scroll]\ntimes=1\nrandom_rest=false\n'
    def register(app, settings, overrides=None):
        return {key: (app.task(key, lambda _tick: TaskResult.DONE), SimpleNamespace(completed=1))
                for key in ('mail', 'exploration', 'personal')}
    svc = build_service(tmp_path, monkeypatch, register=register, config=config)
    save_raw_toml(tmp_path / 'config.toml', config, confirmed=True)
    try:
        svc.enqueue('d1', task=task, times=1)
        svc.start_device('d1')
        svc.pool.get('d1').join(3)
        item = svc.get_queue('d1')[0]
        assert item['status'] == 'done', item['error']
        assert item['completed'] == 1
        assert 'results' in item['result']
        if task == 'daily':
            assert item['result']['results']['mail']['status'] == 'completed'
        else:
            assert item['result']['completed_rounds'] == 1
        history = svc.list_history()
        assert len(history) == 1
        assert history[0]['source'] == 'queue'
        assert history[0]['run_id'] == item['run_id']
    finally:
        svc.close()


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
