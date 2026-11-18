from dataclasses import replace
import pytest
from yys.cli import main
from yys.settings import BattleSettings, GuardSettings, Settings, load


def test_example_is_valid():
    settings = load('config.example.toml')
    assert settings.awakening.difficulty == 10
    assert settings.solo.times == 10


def test_old_exploration_and_bounty_caps_are_ignored(tmp_path):
    from dataclasses import asdict
    path = tmp_path / 'old.toml'
    path.write_text('[exploration]\ntimes=30\nmax_battles=3\nmax_entries=40\n'
                    '[bounty]\nmax_battles=2\n', encoding='utf-8')
    settings = load(path)
    assert 'max_battles' not in asdict(settings.exploration)
    assert 'exploration.max_battles' not in settings.explicit_keys
    assert settings.exploration.times == 30
    assert 'max_entries' not in asdict(settings.exploration)
    assert 'exploration.max_entries' not in settings.explicit_keys
    assert 'max_battles' not in asdict(settings.bounty)


@pytest.mark.parametrize('task', ['exploration', 'scroll'])
@pytest.mark.parametrize('safe_mode', [False, True])
def test_console_task_preparation_does_not_restore_exploration_battle_cap(task, safe_mode):
    from dataclasses import asdict
    from types import SimpleNamespace
    from yys.console.config_store import prepare_task_settings
    from tests.safe_config import SAFE_CONFIG
    original = load(SAFE_CONFIG)
    settings, overrides = prepare_task_settings(original, SimpleNamespace(key=task), 30 if task == 'exploration' else 1, safe_mode=safe_mode)
    assert 'max_battles' not in asdict(settings.exploration)
    assert 'max_entries' not in asdict(settings.exploration)
    if task == 'exploration':
        assert overrides['exploration']['times'] == 30
    else:
        assert settings.exploration.times == original.scroll.exploration_times


@pytest.mark.parametrize('text', ['[soloo]\ntimes=2', '[solo]\ntime=2', '[solo]\ntimes=true',
                                  '[solo]\ntimes=0', '[spirit]\ndifficulty=4', '[solo]\nbuffs=["未知"]',
                                  '[guards]\ninvitations="yes"', '[guards]\nauto_login="true"'])
def test_invalid_config_has_clear_path_and_error(tmp_path,text):
    path=tmp_path/'bad.toml'
    path.write_text(text,encoding='utf-8')
    with pytest.raises(ValueError,match='bad.toml'):
        load(path)


def test_cli_list_and_doctor_never_discover_devices(capsys):
    assert main(['list']) == 0
    assert main(['doctor']) == 0
    output=capsys.readouterr().out
    assert '单人副本' in output and 'missing_images=0' in output and 'UI screens=' in output


def test_every_task_has_its_own_handler_module():
    from maaplus import App
    from yys.handlers.daily import DailyQueue
    from yys.handlers.scroll import ScrollQueue
    from yys.navigation import create_navigator
    from yys.tasks import ALL_TASKS, register_tasks
    from .fakes import FakeDevice

    settings = Settings()
    with App.from_runtime(FakeDevice([], 'idle'), navigator=create_navigator(settings)) as app:
        modules = {key: type(handler).__module__ for key, (_, handler) in register_tasks(app, settings).items()}
    modules.update(daily=DailyQueue.__module__, scroll=ScrollQueue.__module__)
    assert modules == {spec.key: f'yys.handlers.{spec.key}' for spec in ALL_TASKS}


@pytest.mark.parametrize('terminal, flags', [(True, []), (False, []), (True, ['--json'])])
def test_cli_task_uses_the_compact_log_and_keeps_result_json(tmp_path, monkeypatch, capsys, fake_clock,
                                                            terminal, flags):
    from contextlib import contextmanager
    import json
    import sys

    from maaplus import App
    from yys import bootstrap
    from yys.navigation import create_navigator
    from tests.safe_config import SAFE_CONFIG
    from .fakes import FakeDevice, Frame, evidence

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)

    @contextmanager
    def create_app(settings, *, serial, debug_images, trace):
        device = FakeDevice([
            Frame('mail', evidence(('领取邮箱', '无邮件'), ('领取邮箱', '红叉')), 'home'),
            Frame('home', evidence(('庭院灯笼', '加成'))),
        ], 'mail', fake_clock)
        device.trace = trace
        with App.from_runtime(device, navigator=create_navigator(settings), trace=trace) as app:
            yield app

    monkeypatch.setattr(bootstrap, 'create_app', create_app)
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: terminal)
    assert main(['run', 'mail', '--config', str(SAFE_CONFIG), '--confirm-risky', *flags]) == 0
    streams = capsys.readouterr()
    if flags or not terminal:
        assert json.loads(streams.out)['details'] == {'claimed': False}
    else:
        assert streams.out == ''
    assert streams.err.count('[领取邮箱] 完成') == 1
    assert '阶段 CHECK_MAIL' in streams.err


def test_cli_composite_failure_records_the_parent_outcome(tmp_path, monkeypatch, capsys):
    from contextlib import contextmanager
    from maaplus import TaskResult
    from yys import bootstrap, cli, notifications
    from yys.console.history import _parse_run_jsonl
    from yys.handlers.daily import DailyQueue
    from tests.safe_config import SAFE_CONFIG

    @contextmanager
    def create_app(settings, *, serial, debug_images, trace):
        yield trace

    def run_daily(self, trace, tasks, *, interval):
        trace.write('task.tick', task='领取邮箱', result=TaskResult.DONE)
        raise RuntimeError('商店未返回预期画面')

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'create_app', create_app)
    monkeypatch.setattr(cli, 'register_tasks', lambda *args, **kwargs: {})
    monkeypatch.setattr(DailyQueue, 'run', run_daily)
    push = notifications.PushNotifications(tmp_path)
    push.save({'enabled': True, 'provider': 'pushplus', 'token': 'fixture-token'})
    push.close()
    sent = []
    monkeypatch.setattr(notifications, '_post_json',
                        lambda url, payload: sent.append(payload) or {'code': 200})
    assert main(['run', 'daily', '--config', str(SAFE_CONFIG), '--confirm-risky']) == 1
    assert capsys.readouterr().err.count('商店未返回预期画面') == 1
    path, = (tmp_path / '.maaplus/runs').glob('*/run.jsonl')
    info = _parse_run_jsonl(path)
    assert (info['task'], info['outcome']) == ('一键每日', 'failed')
    message, = sent
    assert '一键每日 · 失败' in message['title']
    assert path.parent.name in message['content'] and '商店未返回预期画面' not in message['content']
    traceback_path, = path.parent.glob('failures/*/traceback.txt')
    assert 'in run_daily' in traceback_path.read_text(encoding='utf-8')


def test_cli_initialization_error_preserves_task_name_and_original_traceback(tmp_path, monkeypatch, capsys):
    import json
    from pathlib import Path
    from yys import bootstrap
    from tests.safe_config import SAFE_CONFIG

    def fail_before_scheduler(*args, **kwargs):
        raise KeyError('设备配置记录缺失')

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'create_app', fail_before_scheduler)
    assert main(['run', 'mail', '--config', str(SAFE_CONFIG), '--confirm-risky']) == 1
    assert capsys.readouterr().err.count('设备配置记录缺失') == 1
    path, = (tmp_path / '.maaplus/runs').glob('*/run.jsonl')
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    assert [(r['task'], r['event']) for r in rows] == [('领取邮箱', 'task.started'), ('领取邮箱', 'task.failed')]
    report, = path.parent.glob('failures/*/summary.md')
    assert Path(rows[-1]['report_path']) == report
    assert 'in fail_before_scheduler' in report.with_name('traceback.txt').read_text(encoding='utf-8')


def test_cli_composite_reuses_report_from_failing_child(tmp_path, monkeypatch):
    from contextlib import contextmanager
    import json
    from pathlib import Path
    from maaplus import App
    from yys import bootstrap, cli
    from yys.handlers.daily import DailyQueue
    from tests.safe_config import SAFE_CONFIG
    from .fakes import FakeDevice, Frame

    @contextmanager
    def create_app(settings, *, serial, debug_images, trace):
        device = FakeDevice([Frame('idle')], 'idle')
        device.trace = trace
        with App.from_runtime(device, trace=trace) as app:
            yield app

    def fail_child(tick):
        raise LookupError('领取按钮未出现')

    def run_daily(self, app, tasks, *, interval):
        tasks['mail'].submit()
        app.run(raise_on_failure=True)

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'create_app', create_app)
    monkeypatch.setattr(cli, 'register_tasks', lambda app, *a, **kw: {'mail': app.task('领取邮箱', fail_child, retries=0)})
    monkeypatch.setattr(DailyQueue, 'run', run_daily)
    assert main(['run', 'daily', '--config', str(SAFE_CONFIG), '--confirm-risky']) == 1
    path, = (tmp_path / '.maaplus/runs').glob('*/run.jsonl')
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    errors = [r for r in rows if r['event'] == 'task.failed']
    assert [r['task'] for r in errors] == ['领取邮箱', '一键每日']
    report, = path.parent.glob('failures/*/summary.md')
    assert {Path(r['report_path']) for r in errors} == {report}
    assert 'in fail_child' in report.with_name('traceback.txt').read_text(encoding='utf-8')


def test_run_invalid_times_rejected_before_bootstrap():
    with pytest.raises(SystemExit) as exc:
        main(['run','solo','--times','0','--config','config.example.toml'])
    assert exc.value.code == 1


def test_cli_foster_schedule_records_when_it_ends_before_its_due_time(tmp_path, monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    import time
    from maaplus import App
    from yys import bootstrap, cli
    from yys.console.history import _parse_run_jsonl
    from tests.safe_config import SAFE_CONFIG
    from .fakes import FakeDevice

    @contextmanager
    def create_app(settings, *, serial, debug_images, trace):
        with App.from_runtime(FakeDevice([], 'idle'), trace=trace) as app:
            yield app

    handler = SimpleNamespace(result=None, deadline=SimpleNamespace(due=lambda: time.time() + 3600))
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'create_app', create_app)
    monkeypatch.setattr(cli, 'register_tasks', lambda app, *a, **kw: {'foster': (app.task('寄养', pytest.fail), handler)})
    assert main(['schedule', 'foster', '--max-duration', '1', '--config', str(SAFE_CONFIG), '--confirm-risky']) == 0
    path, = (tmp_path / '.maaplus/runs').glob('*/run.jsonl')
    assert _parse_run_jsonl(path)['outcome'] == 'cancelled'


def _risky_config(tmp_path):
    path = tmp_path / 'risky.toml'
    path.write_text('[device]\nserial = "127.0.0.1:1"\n[qiling]\ntimes = 1\n', encoding='utf-8')
    return path


def test_cli_run_refuses_unconfirmed_risky_config_before_connecting(tmp_path, monkeypatch, capsys):
    # qiling inherits auto_summon/create_room/... defaults: omission is not consent.
    import yys.bootstrap as bootstrap
    monkeypatch.setattr(bootstrap, 'create_app', lambda *a, **k: pytest.fail('connected to a device'))
    with pytest.raises(SystemExit) as exc:
        main(['run', 'qiling', '--times', '1', '--config', str(_risky_config(tmp_path))])
    assert exc.value.code == 1
    captured = capsys.readouterr()
    message = captured.out + captured.err
    assert 'qiling.auto_summon=True' in message and '--confirm-risky' in message


def test_cli_run_accepts_console_receipt_and_rejects_it_after_edit(tmp_path):
    from yys.cli import require_cli_approval
    from yys.console.safety import approve_config
    path = _risky_config(tmp_path)
    approve_config(path, path.read_text(encoding='utf-8'))
    require_cli_approval(path, load(path), 'qiling', confirmed=False)
    path.write_text(path.read_text(encoding='utf-8') + 'max_searches = 3\n', encoding='utf-8')
    with pytest.raises(ValueError, match='qiling.auto_summon'):
        require_cli_approval(path, load(path), 'qiling', confirmed=False)


def test_cli_confirm_risky_is_one_run_only_and_writes_no_receipt(tmp_path, capsys):
    from yys.cli import require_cli_approval
    path = _risky_config(tmp_path)
    require_cli_approval(path, load(path), 'qiling', confirmed=True)
    assert 'qiling.auto_summon=True' in capsys.readouterr().err
    assert not path.with_name(path.name + '.console-approval').exists()
    with pytest.raises(ValueError):
        require_cli_approval(path, load(path), 'qiling', confirmed=False)


def test_cli_safe_config_needs_no_confirmation(tmp_path):
    from yys.cli import require_cli_approval
    path = tmp_path / 'safe.toml'
    path.write_text('[guards]\nauto_login = false\nrestart_on_disconnect = false\n[solo]\ntimes = 1\n', encoding='utf-8')
    require_cli_approval(path, load(path), 'solo', confirmed=False)
