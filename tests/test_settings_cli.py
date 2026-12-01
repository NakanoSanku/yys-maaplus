import pytest
from yys.cli import main
from yys.settings import Settings, load


def test_example_is_valid():
    settings = load('config.example.toml')
    assert settings.awakening.difficulty == 10
    assert settings.solo.times == 10


@pytest.mark.parametrize(('key', 'old', 'new'), [
    ('mail', '领取邮箱', '一键领取邮箱奖励'),
    ('agency', '庭院事务', '一键完成庭院事务'),
    ('bond', '羁绊', '一键祝福吉闻'),
    ('shop', '商店购买', '领取每日免费礼包'),
    ('share', '分享蓝票', '分享首领绘卷领取每日蓝票'),
    ('share', '每日分享首领绘卷领取蓝票', '分享首领绘卷领取每日蓝票'),
    ('weekly_shop', '每周商店', '每周商店购买'),
])
def test_renamed_tasks_have_new_labels_and_keep_old_cli_names(key, old, new):
    from yys.tasks import find_task

    spec = find_task(key)
    assert spec.name == new
    assert find_task(old) is find_task(new) is spec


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


@pytest.mark.parametrize('safe_mode', [False, True])
def test_console_task_preparation_does_not_restore_exploration_battle_cap(safe_mode):
    from dataclasses import asdict
    from types import SimpleNamespace
    from yys.console.config_store import prepare_task_settings
    from tests.safe_config import SAFE_CONFIG
    original = load(SAFE_CONFIG)
    settings, overrides = prepare_task_settings(original, SimpleNamespace(key='exploration'), 30, safe_mode=safe_mode)
    assert 'max_battles' not in asdict(settings.exploration)
    assert 'max_entries' not in asdict(settings.exploration)
    assert overrides['exploration']['times'] == 30


@pytest.mark.parametrize(('task', 'options'), [
    ('mail', {}), ('exploration', {}), ('qiling', {'target_policy': 'existing_only'}), ('lbs', {'page_title': '现世挑战'}),
])
def test_console_safe_mode_resolves_omitted_count_without_changing_config(task, options):
    from tests.safe_config import SAFE_CONFIG
    from yys.console.config_store import prepare_task_settings
    from yys.diagnostics import validate_live_settings
    from yys.tasks import find_task

    stored = load(SAFE_CONFIG)
    spec = find_task(task)
    with pytest.raises(ValueError, match='显式指定'):
        validate_live_settings(stored, spec, None)
    effective, overrides = prepare_task_settings(stored, spec, None, safe_mode=True, options=options)
    assert overrides is None
    config = getattr(effective, task)
    if hasattr(config, 'times'):
        assert config.times == getattr(stored, task).times
    for key, value in options.items():
        assert getattr(config, key) == value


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
    from yys.navigation import create_navigator
    from yys.tasks import ALL_TASKS, register_tasks
    from .fakes import FakeDevice

    settings = Settings()
    with App.from_runtime(FakeDevice([], 'idle'), navigator=create_navigator(settings)) as app:
        modules = {key: type(handler).__module__ for key, (_, handler) in register_tasks(app, settings).items()}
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
    assert streams.err.count('[一键领取邮箱奖励] 完成') == 1
    assert '阶段 CHECK_MAIL' in streams.err


@pytest.mark.parametrize(('task_keys', 'on_preview', 'expect_notice'), [
    (['hyakki'], True, True),
    (['hyakki'], False, False),
    (['weekly_shop'], True, False),
])
def test_cli_preview_uses_the_same_notification_scope(tmp_path, monkeypatch, fake_clock,
                                                      task_keys, on_preview, expect_notice):
    from contextlib import contextmanager

    from maaplus import App, DONE
    from yys import bootstrap, cli, notifications
    from yys.handlers.common import HandlerResult, Status
    from yys.logic import traced_handler
    from yys.tasks import find_task
    from tests.safe_config import SAFE_CONFIG
    from .fakes import FakeDevice, Frame

    @contextmanager
    def create_app(settings, *, serial, debug_images, trace):
        device = FakeDevice([Frame('entry', {})], 'entry', fake_clock)
        device.trace = trace
        with App.from_runtime(device, trace=trace) as app:
            yield app

    class Preview:
        result = HandlerResult(Status.COMPLETED, '当前有 20 张百鬼夜行门票', {'previewed': True})

        def __call__(self, tick):
            return DONE

    def register(app, settings, **kwargs):
        handler = Preview()
        return {'hyakki': (app.task(find_task('hyakki').name, traced_handler(handler)), handler)}

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'create_app', create_app)
    monkeypatch.setattr(cli, 'register_tasks', register)
    push = notifications.PushNotifications(tmp_path)
    push.save({'enabled': True, 'provider': 'pushplus', 'token': 'fixture',
               'task_keys': task_keys, 'on_preview': on_preview})
    push.close()
    sent = []
    monkeypatch.setattr(notifications, '_post_json', lambda url, payload: sent.append(payload) or {'code': 200})
    assert main(['run', 'hyakki', '--config', str(SAFE_CONFIG), '--confirm-risky']) == 0
    assert len(sent) == int(expect_notice)
    if expect_notice:
        assert '百鬼夜行（仅预览）' in sent[0]['title'] and '当前有 20 张百鬼夜行门票' in sent[0]['content']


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
    assert [(r['task'], r['event']) for r in rows] == [('一键领取邮箱奖励', 'task.started'), ('一键领取邮箱奖励', 'task.failed')]
    report, = path.parent.glob('failures/*/summary.md')
    assert Path(rows[-1]['report_path']) == report
    assert 'in fail_before_scheduler' in report.with_name('traceback.txt').read_text(encoding='utf-8')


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
