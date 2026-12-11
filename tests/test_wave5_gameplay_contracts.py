from dataclasses import replace
from datetime import datetime, timedelta

from yys.console import arbitration, plans
from yys.console.daily_goals import GOAL_TASKS, _bounds
from yys.console.models import QueueItem
from yys.console.safety import LIVE_CHECK_FORBIDDEN, active_safety_warnings
from yys.console.task_info import TASK_INFO, task_catalog
from yys.pending_journals import FILES
from yys.settings import Settings
from yys.tasks import ALL_TASKS, CUT_IN_CANDIDATES, LIVE_VERIFIED_TASKS, TEAM_PRESET_KEYS, task_run_settings, validate_task_options
from yys.telemetry import CHINA


def test_spending_intent_registries_and_live_probe_gate():
    assert {'otherworld_demon', 'delegation', 'guild_daily', 'soul_cleanup', 'weekly_shop', 'courtyard_sweep',
            'barrier_synth', 'bet', 'dojo'} <= FILES.keys()
    settings = Settings()
    for key in LIVE_CHECK_FORBIDDEN:
        section, field = key.split('.')
        assert hasattr(getattr(settings, section), field), key
    for section in ('otherworld_demon', 'event_tower', 'true_orochi', 'yokai_seal', 'six_paths_realms', 'plugins', 'weekly_shop'):
        field = 'free_refresh' if section == 'weekly_shop' else 'enabled'
        configured = replace(settings, **{section: replace(getattr(settings, section), **{field: True})})
        key = f'{section}.{field}'
        task = 'event_tower' if section == 'plugins' else section
        assert key in LIVE_CHECK_FORBIDDEN
        assert key in {row['key'] for row in active_safety_warnings(configured, task)}


def test_stamina_and_arbitration_registries_cover_new_gameplay():
    stamina = {'liudao', 'liudao_jue', 'six_paths_realms', 'digui', 'bounty'}
    assert stamina <= plans.STAMINA_TASKS
    assert {'dark_domain', 'dojo', 'duel', 'bet'} <= arbitration.TIERS[1]
    assert {'liudao', 'liudao_jue', 'six_paths_realms', 'qiling', 'hero_experience', 'hero_skill', 'true_orochi',
            'otherworld_demon'} <= arbitration.TIERS[4]
    priorities = [task for group in arbitration.TIERS.values() for task in group]
    assert len(priorities) == len(set(priorities))

    for task in stamina - {'bounty'}:
        plan = {'max_stamina_budget': 60, 'budget_reserved': 0, 'items': [{'task': task}]}
        reason, _, limit = plans.admission(plan, QueueItem('trial', task, task, times=1, plan_index=0))
        assert reason and limit is None and plan['budget_reserved'] == 0


def test_task_metadata_consistency_and_daily_windows():
    settings = Settings()
    keys = {spec.key for spec in ALL_TASKS}
    assert LIVE_VERIFIED_TASKS == {key for key, info in TASK_INFO.items() if info.verified}
    assert set(TEAM_PRESET_KEYS) <= keys
    assert TEAM_PRESET_KEYS == {row['key'] for row in task_catalog() if row.get('supports_team_preset')}
    assert all(hasattr(getattr(settings, key), 'preset_enabled') and hasattr(getattr(settings, key), 'preset')
               for key in TEAM_PRESET_KEYS)
    assert validate_task_options('duel', {'team_preset': '1-2'}) == {'team_preset': '1-2'}
    for key in ('duel', 'dojo'):
        configured, _ = task_run_settings(settings, key, 1, options={'team_preset': '1-2'})
        assert getattr(configured, key).preset_enabled and getattr(configured, key).preset == '1-2'
    assert 'delegation' in CUT_IN_CANDIDATES
    assert {'digui', 'guild_boss', 'guild_feast', 'courtyard_sweep'} <= set(GOAL_TASKS)
    assert 'otherworld_demon' not in GOAL_TASKS

    game_day = datetime(2026, 12, 12, 6, tzinfo=CHINA)
    assert _bounds('digui', game_day.date(), game_day) == (game_day, game_day + timedelta(hours=18), True)
    assert _bounds('guild_boss', game_day.date(), game_day) == (
        game_day.replace(hour=10), game_day.replace(hour=23), True)
    day_after = game_day + timedelta(days=1)
    assert _bounds('guild_boss', day_after.date(), day_after)[2] is False
