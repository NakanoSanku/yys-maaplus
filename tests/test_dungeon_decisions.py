from tests.safe_config import SAFE_CONFIG
from dataclasses import replace
from itertools import product, permutations
from datetime import datetime, timezone, timedelta
import pytest
from yys.decisions import team_ready, choose_digui, daily_target, rest_rounds, rest_range, qiling_map
from yys.decisions import mark_region, merge
from yys.settings import Settings, load
from yys.diagnostics import validate_live_settings
from yys.tasks import find_task
from yys.decisions import guild_day


def test_all_team_readiness_combinations():
    for role, size, challenge, levels, empty in product(('leader', 'member'), (2, 3), (False, True), range(4), (False, True)):
        expected = role == 'leader' and challenge and (size == 2 or levels >= 2 or not empty)
        assert team_ready(role, size, challenge, levels, empty) is expected


def test_all_digui_card_states_and_bounty_priority():
    # Each card: hidden, ordinary, bounty, selected, rejected, known bounty.
    for states in product(range(6), repeat=5):
        cards = [(index, state != 0, state == 2) for index, state in enumerate(states)]
        selected = {index for index, state in enumerate(states) if state == 3}
        rejected = {index for index, state in enumerate(states) if state == 4}
        known = {index for index, state in enumerate(states) if state == 5}
        for bounty_only in (False, True):
            eligible = [i for i, visible, bounty in cards if visible and i not in selected | rejected
                        and (bounty if bounty_only else i not in known)]
            bounty_indices = {i for i, _, bounty in cards if bounty} if bounty_only else known
            choice = choose_digui(range(len(cards)), lambda index: cards[index][1], selected, rejected,
                                  bounty_indices, bounty_only=bounty_only)
            assert choice == (eligible[0] if eligible else None)
    for requested, available in product(range(1, 8), range(4)):
        assert daily_target(requested, available) == min(requested, available)


def test_rest_distribution_rounding_boundaries_and_guild_reset():
    for a, b in product(range(5, 11), repeat=2):
        assert rest_rounds(a, b) == (a + b + 1) // 2
    for sample, expected in ((0, (120,240)), (.549999, (120,240)), (.55, (241,380)),
                             (.899999, (241,380)), (.9, (381,500)), (.999999, (381,500))):
        assert rest_range(sample) == expected
    china = timezone(timedelta(hours=8))
    assert guild_day(datetime(2026, 11, 13, 5, 59, tzinfo=china)).isoformat() == '2026-11-12'
    assert guild_day(datetime(2026, 11, 13, 6, 0, tzinfo=china)).isoformat() == '2026-11-13'


def test_qiling_all_eight_targets_and_map_direction():
    for index, target in enumerate(('镇墓兽', '火灵', '茨球', '小黑', '针女', '薙魂', '月魔兔', '狐火')):
        assert qiling_map(target) == (index < 4, index % 4)


def test_marking_all_positions_permutation_and_missing_center_inference():
    boxes = [(x - 51, 297, 102, 6) for x in (220, 420, 640, 860, 1060)] + [(589, 437, 102, 6)]
    expected = [mark_region(boxes, position) for position in range(6)]
    assert all(expected)
    for permutation in permutations(boxes):
        assert [mark_region(permutation, position) for position in range(6)] == expected
    assert mark_region(boxes[:2] + boxes[3:], 2) is not None
    assert mark_region([], 0) is None
    assert mark_region(boxes[:2], 0) is None
    assert len(merge(boxes + boxes)) == 6


def test_source_defaults_and_safe_profile():
    defaults = Settings()
    assert defaults.digui.normal_level == 1
    assert defaults.personal.strategy == 'auto'
    assert defaults.team.role == 'member' and not defaults.team.create_room
    assert defaults.team.accept_invites == 'manual' and not defaults.team.auto_invite
    # 式盘 choice follows the in-game 结契设置 by user decision (2026-11-13): no compass clicks.
    assert defaults.qiling.auto_summon and not defaults.qiling.intermediate_compass
    assert defaults.qiling.accept_invites == 'manual'
    assert not any((defaults.qiling.invite_friends, defaults.qiling.auto_invite))
    assert not hasattr(defaults.qiling, 'max_searches')
    assert defaults.team.times == defaults.qiling.times == 520
    safe = load(SAFE_CONFIG)
    for key in ('team', 'digui', 'secret', 'qiling', 'hero_experience', 'hero_skill'):
        validate_live_settings(safe, find_task(key), 1)
    load('config.example.toml')


def test_digui_safe_mode_uses_the_device_trial_count_when_unset():
    from yys.console.config_store import prepare_task_settings

    settings = load(SAFE_CONFIG)
    settings = replace(settings, digui=replace(settings.digui, times=1))
    _, overrides = prepare_task_settings(settings, find_task('digui'), None, safe_mode=True)
    assert overrides == {'digui': {'times': 1}}


@pytest.mark.parametrize('key,options,flag', [
    ('team', {'role': 'leader'}, 'create_room'), ('qiling', {'mode': 'leader'}, 'create_room'),
    ('digui', {}, 'preset_enabled'), ('secret', {}, 'preset_enabled'), ('qiling', {}, 'preset_enabled'),
    ('personal', {}, 'preset_enabled'), ('guild', {}, 'preset_enabled'),
    ('qiling', {}, 'auto_summon'), ('qiling', {}, 'intermediate_compass'),
    ('hero_skill', {}, 'upgrade_skill'), ('hero_experience', {}, 'suppress_boost_reminder'),
])
def test_live_check_requires_explicit_sensitive_opt_in(key, options, flag, tmp_path):
    settings = load(SAFE_CONFIG)
    settings = replace(settings, **{key: replace(getattr(settings, key), **options, **{flag: True})})
    # Programmatic defaults/replacements are not evidence of an explicit TOML choice.
    with pytest.raises(ValueError, match='explicit'):
        validate_live_settings(settings, find_task(key), 1)
    path = tmp_path / 'explicit.toml'
    source = open(SAFE_CONFIG, encoding='utf-8-sig').read()
    import re
    section = re.search(r'(?ms)^\[' + key + r'\]\n(.*?)(?=^\[|\Z)', source)
    content = section.group(1)
    for field, value in {**options, flag: True}.items():
        literal = ('true' if value else 'false') if isinstance(value, bool) else f'"{value}"'
        if re.search(r'^' + field + r'\s*=', content, re.M):
            content = re.sub(r'^' + field + r'\s*=.*$', field + ' = ' + literal, content, flags=re.M)
        else:
            content += field + ' = ' + literal + '\n'
    path.write_text(source[:section.start(1)] + content + source[section.end(1):], encoding='utf-8')
    validate_live_settings(load(path), find_task(key), 1)
