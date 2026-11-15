from dataclasses import replace
import pytest
from yys.cli import main
from yys.settings import BattleSettings, GuardSettings, Settings, load


def test_example_is_valid():
    settings = load('config.example.toml')
    assert settings.awakening.difficulty == 10
    assert settings.solo.times == 10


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
    assert '单人副本' in output and 'missing_generated_images=0' in output


def test_run_invalid_times_rejected_before_bootstrap():
    with pytest.raises(SystemExit) as exc:
        main(['run','solo','--times','0','--config','config.example.toml'])
    assert exc.value.code == 1
