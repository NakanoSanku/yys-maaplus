"""Player profiles combine conservative settings, a queue and an optional daily schedule."""
from __future__ import annotations

from copy import deepcopy
from difflib import unified_diff
from pathlib import Path

from .config_migrations import patch_document


_BASE = {
    'guards': {'auto_login': False, 'restart_on_disconnect': False, 'auto_confirm_kicked': False,
               'invitations': 'refuse'},
    'personal': {'strategy': 'off'},
    'qiling': {'auto_summon': False, 'create_room': False, 'times': 1},
    'hero_experience': {'upgrade_skill': False, 'suppress_boost_reminder': False, 'times': 1},
    'hero_skill': {'upgrade_skill': False, 'suppress_boost_reminder': False, 'times': 1},
    'liudao': {'double_chest': False}, 'liudao_jue': {'double_chest': False, 'summon_shop': False, 'shop_buy': False},
    'ultra': {'enabled': False, 'auto_summon': False}, 'monthly': {'enabled': False},
    'lbs': {'enabled': False}, 'dojo': {'enabled': False},
}

# Items are (task key, runs). Schedule templates are proposals until imported by the operator.
_PROFILES = {
    'starter': ('新手开荒', '08:00', (('mail', 1), ('agency', 1), ('exploration', 1)), {'exploration': {'times': 1}}),
    'hoarder': ('屯屯鼠', '08:30', (('mail', 1), ('shop', 1), ('foster', 1)), {'bounty': {'mode': 'claim_only'}}),
    'duelist': ('斗技冲分', '20:00', (('mail', 1), ('duel', 3)), {'duel': {'times': 3}}),
    'guild_grinder': ('寮肝帝', '19:00', (('agency', 1), ('guild', 3), ('barrier_card', 1),
                                      ('guild_daily', 1), ('guild_boss', 1), ('guild_feast', 1)),
                     {'guild': {'times': 3}}),
    'safe_probe': ('安全试运行', '09:00', (('mail', 1),), {'solo': {'times': 1, 'buffs': []}}),
}


def profile(name):
    try:
        title, when, tasks, overrides = _PROFILES[name]
    except (KeyError, TypeError):
        raise ValueError(f'未知玩家画像 {name!r}') from None
    patch = deepcopy(_BASE)
    for section, values in overrides.items():
        patch.setdefault(section, {}).update(values)
    plan = {'id': 'profile-' + name, 'name': title, 'items': [{'task': key, 'times': n} for key, n in tasks],
            'rounds': 1, 'rest': False}
    schedule = {'name': title, 'kind': 'daily', 'time_hhmm': when, 'enabled': False,
                'target_type': 'preset', 'target_key': plan['id']}
    return {'id': name, 'name': title, 'config': patch, 'plan': plan, 'schedule': schedule}


def profiles():
    return [profile(name) for name in _PROFILES]


DAILY_COLLECTION_PLAN = {
    'id': 'daily-collection', 'name': '每日一键收菜',
    'items': [{'task': key, 'times': 1} for key in ('mail', 'flower', 'stamina_box', 'experience_box', 'delegation')],
    'rounds': 1, 'rest': False,
}


def apply_profile(path: Path, name: str, *, dry_run: bool, confirmed: bool = False, before_save=None):
    from .console.config_store import save_raw_toml
    from .console.safety import active_safety_warnings
    from .settings import parse_toml

    template = profile(name)
    exists = path.is_file()
    previous = path.read_bytes().decode('utf-8-sig') if exists else ''
    if exists:
        parse_toml(previous, source=path)
    content = patch_document(previous if exists else 'schema_version = 1\n', template['config'])
    settings = parse_toml(content, source=path)
    result = {'saved': False, 'diff': ''.join(unified_diff(previous.splitlines(True), content.splitlines(True),
                                                          fromfile=path.name, tofile=path.name)),
              'warnings': active_safety_warnings(settings), 'plan': template['plan'], 'schedule': template['schedule']}
    if not dry_run:
        if before_save is not None:
            result['hot_reload'] = before_save(settings)
        result.update(save_raw_toml(path, content, confirmed=confirmed, preserve_newlines=True))
    return result
