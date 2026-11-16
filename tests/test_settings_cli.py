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
    from yys.console.task_settings import prepare_task_settings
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


def test_run_invalid_times_rejected_before_bootstrap():
    with pytest.raises(SystemExit) as exc:
        main(['run','solo','--times','0','--config','config.example.toml'])
    assert exc.value.code == 1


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
    assert 'qiling.auto_summon=True' in capsys.readouterr().out
    assert not path.with_name(path.name + '.console-approval').exists()
    with pytest.raises(ValueError):
        require_cli_approval(path, load(path), 'qiling', confirmed=False)


def test_cli_safe_config_needs_no_confirmation(tmp_path):
    from yys.cli import require_cli_approval
    path = tmp_path / 'safe.toml'
    path.write_text('[guards]\nauto_login = false\nrestart_on_disconnect = false\n[solo]\ntimes = 1\n', encoding='utf-8')
    require_cli_approval(path, load(path), 'solo', confirmed=False)
