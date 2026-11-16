"""CLI-equivalent task validation and live-check validation."""
from dataclasses import replace
from typing import Any
from ..settings import Settings
from ..tasks import ACTIVITY_KEYS, BattleSpec
from ..diagnostics import validate_live_settings

NON_BATTLE_ONCE_KEYS = {
    'daily',
    'signin',
    'agency',
    'mail',
    'shop',
    'weekly_shop',
    'foster',
    'share',
    'flower',
    'bond',
    'illustration',
    'courtyard_bonus',
}

BATTLE_OVERRIDE_KEYS = (
    'solo',
    'sougenbi',
    'spirit',
    'awakening',
    'personal',
    'guild',
    'exploration',
    'team',
    'digui',
    'secret',
    'qiling',
    'hero_experience',
    'hero_skill',
    'liudao',
) + ACTIVITY_KEYS

def prepare_task_settings(
    settings: Settings,
    spec: BattleSpec,
    times: int | None,
    *,
    device_serial: str = '',
    safe_mode: bool = False,
) -> tuple[Settings, dict[str, dict[str, Any]] | None]:
    """Validate and adjust settings for a task run, applying --live-check rules when safe_mode."""
    if spec.key in ACTIVITY_KEYS:
        config = getattr(settings, spec.key)
        if not getattr(config, 'enabled', True):
            raise ValueError(f'{spec.key}: event disabled by default; set enabled=true explicitly')
        if spec.key in ('monthly', 'event_phase2') and not config.page_title.strip():
            raise ValueError(f'{spec.key}.page_title must be the current event title before connecting')

    if spec.key in NON_BATTLE_ONCE_KEYS and times not in (None, 1):
        raise ValueError('Non-battle flows execute once')
    if times is not None and times < 1:
        raise ValueError('--times 必须为正整数')

    effective_settings = settings
    if safe_mode:
        validate_live_settings(effective_settings, spec, times)
        if device_serial and device_serial != effective_settings.device.serial:
            raise ValueError('safe_mode (live-check) forbids overriding the safe profile device address')

    if spec.key == 'scroll':
        scroll = replace(effective_settings.scroll, times=times or effective_settings.scroll.times)
        explore = replace(
            effective_settings.exploration,
            times=scroll.exploration_times,
            stop_when_tickets_full=True,
        )
        personal = replace(effective_settings.personal, times=scroll.personal_times)
        guild = effective_settings.guild
        effective_settings = replace(
            effective_settings,
            scroll=scroll,
            exploration=explore,
            personal=personal,
            guild=guild,
        )

    if spec.key == 'bounty' and times is not None:
        effective_settings = replace(
            effective_settings,
            bounty=replace(effective_settings.bounty, times=times),
        )

    overrides = (
        {spec.key: {'times': times}}
        if times is not None and spec.key in BATTLE_OVERRIDE_KEYS
        else None
    )
    return effective_settings, overrides
