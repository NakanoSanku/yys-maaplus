"""The config form's choices and omitted-value defaults must match yys/settings.py."""
from dataclasses import replace
from pathlib import Path
import re
import pytest
from yys.settings import Settings
from yys.tasks import TASK_CHALLENGE_OPTIONS

SOURCE = (Path(__file__).parents[1] / 'console/web/src/views/TaskPreferencesForm.tsx').read_text(encoding='utf-8')


@pytest.mark.parametrize('key', ['ultra', 'dojo', 'lbs', 'monthly'])
def test_activity_device_form_can_enable_and_label_activity_without_per_run_override(key, tmp_path):
    from yys.console.config_store import render_form_patch
    from yys.console.task_info import task_catalog
    from yys.settings import load as load_settings

    spec = next(task for task in task_catalog() if task['key'] == key)
    assert spec['device_options']['enabled']['values'] == (False, True)
    assert spec['device_options']['page_title']['kind'] == 'text'
    assert 'enabled' not in spec['challenge_options']
    target = tmp_path / 'activity.toml'
    target.write_text(render_form_patch(target, {key: {'enabled': True, 'page_title': '本期挑战'}}), encoding='utf-8')
    activity = getattr(load_settings(target), key)
    assert activity.enabled and activity.page_title == '本期挑战'


def _options(name: str) -> list[str]:
    block = re.search(rf'export const {name} = \[(.*?)\];', SOURCE, re.S)
    assert block, name
    return re.findall(r"value: '([^']+)'", block.group(1))


def _accepted(section: str, field: str, candidates: list[str]) -> list[str]:
    accepted = []
    for value in candidates:
        try:
            replace(getattr(Settings(), section), **{field: value})
        except ValueError:
            continue
        accepted.append(value)
    return accepted


@pytest.mark.parametrize('name, section, field, universe', [
    ('FOSTER_STRATEGY_OPTIONS', 'foster', 'strategy', [
        'all_cards', 'taiko_only', 'douyu_only', 'taiko_required', 'douyu_required', 'off',
    ]),
    ('FOSTER_SEARCH_SCOPE_OPTIONS', 'foster', 'search_scope', ['all', 'friends', 'cross_region', 'guild']),
])
def test_form_options_are_exactly_what_the_back_end_accepts(name, section, field, universe):
    offered = _options(name)
    assert offered == _accepted(section, field, offered), 'form offers a value the back end rejects'
    assert set(offered) == set(_accepted(section, field, universe)), 'form is missing an accepted value'


@pytest.mark.parametrize('pattern, section, field', [
    (r"strVal\(fosterSec, 'strategy', '([^']+)'\)", 'foster', 'strategy'),
    (r"strVal\(fosterSec, 'search_scope', '([^']+)'\)", 'foster', 'search_scope'),
    (r"boolVal\(guardSec, 'auto_login', (\w+)\)", 'guards', 'auto_login'),
    (r"boolVal\(guardSec, 'auto_confirm_kicked', (\w+)\)", 'guards', 'auto_confirm_kicked'),
    (r"boolVal\(guardSec, 'restart_on_disconnect', (\w+)\)", 'guards', 'restart_on_disconnect'),
])
def test_form_shows_the_real_default_when_a_field_is_omitted(pattern, section, field):
    shown = re.search(pattern, SOURCE)
    assert shown, pattern
    actual = getattr(getattr(Settings(), section), field)
    expected = str(actual).lower() if isinstance(actual, bool) else str(actual)
    assert shown.group(1) == expected


@pytest.mark.parametrize('field', ('strategy',))
def test_personal_catalog_choices_are_valid_and_include_the_default(field):
    offered = list(TASK_CHALLENGE_OPTIONS['personal'][field]['values'])
    assert offered == _accepted('personal', field, offered)
    assert getattr(Settings().personal, field) in offered


def test_bounty_entry_wait_options_apply_only_to_challenge_modes():
    from yys.console.config_store import record_task_parameters

    option = TASK_CHALLENGE_OPTIONS['bounty']['start_wait_seconds']
    config = Settings().bounty
    assert config.start_wait_seconds == 0
    assert option['values'] == (0, 5, 10, 15, 30, 60)
    assert option['visible_when']['one_of'] == ('fight', 'fight_owned')
    for value in option['values']:
        parameters = record_task_parameters('bounty', replace(config, start_wait_seconds=value))
        assert parameters['options']['start_wait_seconds'] == value
    for value in (True, -1, 1, 5.0, '5', 61):
        with pytest.raises(ValueError, match='入战等待'):
            replace(config, start_wait_seconds=value)


def test_mail_confirmation_limit_is_recorded():
    from yys.console.config_store import record_task_parameters

    config = Settings().mail
    option = TASK_CHALLENGE_OPTIONS['mail']['confirm_wait_seconds']
    assert config.confirm_wait_seconds == 0
    assert option['values'] == (0, 5, 10, 15, 30, 60)
    assert 'visible_when' not in option
    with pytest.raises(ValueError, match='邮箱确认框等待'):
        replace(config, confirm_wait_seconds=True)
    assert record_task_parameters('mail', replace(config, confirm_wait_seconds=5)) == {
        'times': None, 'options': {'confirm_wait_seconds': 5},
    }


def test_qiling_search_limit_is_recorded_and_applies_only_to_solo_search():
    from yys.console.config_store import record_task_parameters
    from yys.tasks import task_run_settings

    defaults = Settings()
    assert defaults.qiling.search_attack_limit == 0
    for value in (True, -1, 1.0, '1', 1_000_000):
        with pytest.raises(ValueError, match='探查上限'):
            task_run_settings(defaults, 'qiling', 3, options={'search_attack_limit': value})
    selected, _ = task_run_settings(defaults, 'qiling', 3, options={'search_attack_limit': 4})
    parameters = record_task_parameters('qiling', selected.qiling, 3)
    assert parameters['options']['search_attack_limit'] == 4
    assert parameters['options']['mode'] == 'single'
    assert parameters['options']['target_policy'] == 'search'

    with pytest.raises(ValueError, match='适用于单人契灵'):
        task_run_settings(defaults, 'qiling', 3, options={'target_policy': 'existing_only', 'search_attack_limit': 4})
    with pytest.raises(ValueError, match='超出可选范围'):
        task_run_settings(defaults, 'qiling', 3, options={'target_policy': 'inspect'})
    group = replace(defaults, qiling=replace(selected.qiling, mode='leader'))
    with pytest.raises(ValueError, match='适用于单人契灵'):
        task_run_settings(group, 'qiling', 3, options={'search_attack_limit': 4})


def test_share_feedback_options_preserve_the_device_default_and_validate_overrides():
    from yys.console.config_store import record_task_parameters
    from yys.tasks import task_run_settings

    defaults = Settings()
    field = TASK_CHALLENGE_OPTIONS['share']['feedback_wait_seconds']
    assert field['values'] == (3, 5, 10, 15, 30) and defaults.share.feedback_wait_seconds == 3
    assert 'visible_when' not in field
    configured, _ = task_run_settings(defaults, 'share', 1, options={'feedback_wait_seconds': 10})
    assert record_task_parameters('share', configured.share, 1) == {
        'times': None, 'options': {'feedback_wait_seconds': 10},
    }
    for invalid in (True, '5', 0, 6, 31):
        with pytest.raises(ValueError, match='分享反馈等待时限'):
            task_run_settings(defaults, 'share', 1, options={'feedback_wait_seconds': invalid})


def test_duel_match_wait_is_configurable_and_recorded():
    from yys.console.config_store import record_task_parameters
    from yys.tasks import task_run_settings

    defaults = Settings()
    field = TASK_CHALLENGE_OPTIONS['duel']['start_wait_seconds']
    assert field['values'] == (0, 5, 10, 15, 30, 60) and defaults.duel.start_wait_seconds == 0
    for seconds in field['values']:
        settings, _ = task_run_settings(defaults, 'duel', 2, options={'start_wait_seconds': seconds})
        assert record_task_parameters('duel', settings.duel, 2) == {
            'times': 2, 'options': {'start_wait_seconds': seconds, 'mode': 'auto_battle',
                                    'target_score': 0, 'stop_on_honor_full': False, 'max_loss_streak': 0,
                                    'team_preset': False},
        }
    for invalid in (True, '5', 4, 61):
        with pytest.raises(ValueError, match='匹配确认时限'):
            task_run_settings(defaults, 'duel', 2, options={'start_wait_seconds': invalid})


def test_schedule_form_cut_in_task_list_matches_the_back_end():
    from yys.tasks import CUT_IN_KEYS, DEFAULT_CUT_IN_KEYS
    from yys.console.task_info import task_catalog
    tasks = task_catalog()
    assert {item['key'] for item in tasks if item['supports_cut_in']} == CUT_IN_KEYS
    assert {item['key'] for item in tasks if item['default_cut_in']} == DEFAULT_CUT_IN_KEYS
