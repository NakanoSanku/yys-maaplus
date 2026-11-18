"""The config form's choices and omitted-value defaults must match yys/settings.py."""
from dataclasses import replace
from pathlib import Path
import re
import pytest
from yys.settings import Settings

SOURCE = (Path(__file__).parents[1] / 'console/web/src/views/ConfigEditorView.tsx').read_text(encoding='utf-8')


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
    ('PERSONAL_STRATEGY_OPTIONS', 'personal', 'strategy', ['auto', 'off', 'keep', 'drop', 'normal']),
    ('EXPLORATION_FODDER_OPTIONS', 'exploration', 'fodder', ['off', 'n', 'material', 'normal', 'white']),
    ('FOSTER_STRATEGY_OPTIONS', 'foster', 'strategy', ['all_cards', 'taiko_only', 'douyu_only', 'off']),
])
def test_form_options_are_exactly_what_the_back_end_accepts(name, section, field, universe):
    offered = _options(name)
    assert offered == _accepted(section, field, offered), 'form offers a value the back end rejects'
    assert set(offered) == set(_accepted(section, field, universe)), 'form is missing an accepted value'


@pytest.mark.parametrize('pattern, section, field', [
    (r"strVal\(personalSec, 'strategy', '([^']+)'\)", 'personal', 'strategy'),
    (r"strVal\(explorationSec, 'fodder', '([^']+)'\)", 'exploration', 'fodder'),
    (r"strVal\(fosterSec, 'strategy', '([^']+)'\)", 'foster', 'strategy'),
    (r"numVal\(fosterSec, 'max_pages', (\d+)\)", 'foster', 'max_pages'),
    (r"boolVal\(guardSec, 'auto_login', (\w+)\)", 'guards', 'auto_login'),
    (r"boolVal\(guardSec, 'auto_confirm_kicked', (\w+)\)", 'guards', 'auto_confirm_kicked'),
    (r"boolVal\(guardSec, 'restart_on_disconnect', (\w+)\)", 'guards', 'restart_on_disconnect'),
    (r"numVal\(devSec, 'interval_ms', (\d+)\)", 'device', 'interval_ms'),
    (r"boolVal\(bountySec, 'owned_only', (\w+)\)", 'bounty', 'owned_only'),
])
def test_form_shows_the_real_default_when_a_field_is_omitted(pattern, section, field):
    shown = re.search(pattern, SOURCE)
    assert shown, pattern
    actual = getattr(getattr(Settings(), section), field)
    expected = str(actual).lower() if isinstance(actual, bool) else str(actual)
    assert shown.group(1) == expected


def test_schedule_form_cut_in_task_list_matches_the_back_end():
    import re
    from pathlib import Path
    from yys.tasks import CUT_IN_KEYS
    source = Path('console/web/src/views/SchedulesView.tsx').read_text(encoding='utf-8')
    block = re.search(r'CUT_IN_TASK_KEYS = new Set\(\[(.*?)\]\)', source, re.S).group(1)
    assert set(re.findall(r"'([a-z_]+)'", block)) == set(CUT_IN_KEYS)
