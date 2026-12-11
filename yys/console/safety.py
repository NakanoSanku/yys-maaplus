"""Active safety switches and content-bound explicit console approval."""
from dataclasses import fields, is_dataclass
import hashlib
from pathlib import Path
from typing import Any
from ..settings import Settings
from .models import atomic_write_text


GUILD_OFFICER_PERMISSIONS = {'open_activity': 'allow_open_activities', 'merit_rewards': 'allow_merit_rewards'}

RISKY_TRUE_FIELDS = {
    'auto_summon',
    'auto_invite',
    'dispatch_missions',
    'invite_friends',
    'shop_buy',
    'mystery_allow_jade',
    'free_refresh',
    'summon_shop',
    'double_chest',
    'collect_permanent_jade',
    'create_room',
    'preset_enabled',
    'intermediate_compass',
    'upgrade_skill',
    'suppress_boost_reminder',
    'share_reward',
    'auto_login',
    'push_login_verification_image',
    'auto_confirm_kicked',
    'auto_repair_display',
    'auto_start_emulator',
    'restart_on_disconnect',
    'enabled',
    *GUILD_OFFICER_PERMISSIONS.values(),
}

LIVE_CHECK_FORBIDDEN = frozenset({
    'device.auto_repair_display', 'device.auto_start_emulator',
    'guards.on_no_stamina', 'guards.auto_cleanup_on_soul_full', 'guards.auto_preemptive_soul_cleanup',
    'guards.push_login_verification_image',
    'account_switch.login_id',
    'soul_cleanup.dry_run', 'barrier_synth.enabled', 'bet.enabled',
    'guild_daily.wish_name', 'guild_daily.gift_scope', 'guild_daily.donate_jade',
    'guild_daily.donate_materials', 'guild_daily.donate_medals',
    'delegation.dispatch_missions', 'event_tower.stamina_budget', 'event_tower.boss_budget',
    'weekly_shop.mystery_allow_jade', 'weekly_shop.free_refresh', 'duel.mode', 'demon_encounter.join_boss',
    'demon_encounter.challenge_discovered', 'team.auto_invite', 'team.accept_invites',
    'qiling.auto_invite', 'qiling.accept_invites', 'hyakki.invite_friend',
    'true_orochi.mode', 'yokai_seal.match_mode',
    'otherworld_demon.enabled', 'event_tower.enabled', 'true_orochi.enabled', 'yokai_seal.enabled',
    'six_paths_realms.enabled', 'plugins.enabled', 'six_paths_realms.double_chest', 'kirin.buffs', 'guild_boss.buffs',
    'duel.score_tiers',
    'courtyard_sweep.collect_permanent_jade',
    'dojo.challenge_master', 'dojo.master_dry_run', 'dojo.master_preset',
    *(f'guild_officer.{field}' for field in GUILD_OFFICER_PERMISSIONS.values()),
})


def require_guild_officer_permission(settings, action, *, live_check=False):
    if live_check:
        raise ValueError('--live-check 仅允许寮管理官只读审计和预览')
    field = GUILD_OFFICER_PERMISSIONS.get(action)
    if field is None or getattr(settings, field) is not True:
        raise ValueError(f'请在 [guild_officer] 明确授权 {field or action}')


def active_safety_warnings(settings: Settings, task: str | None = None) -> list[dict[str, Any]]:
    """Include inherited defaults: omission is not consent to resource or social actions."""
    sections = None if task is None else {'device', 'guards', task}
    if task in ('monthly', 'event_tower') and settings.plugins.enabled:
        sections.add('plugins')
    warnings = []
    for section in fields(settings):
        if sections is not None and section.name not in sections:
            continue
        value = getattr(settings, section.name)
        if not is_dataclass(value):
            continue
        for field in fields(value):
            if section.name == 'qiling' and field.name == 'auto_summon' and not value.summon_enabled:
                continue
            if section.name == 'lbs' and field.name == 'create_room':
                continue
            if section.name == 'courtyard_sweep' and field.name == 'collect_permanent_jade' and value.dry_run:
                continue
            current = getattr(value, field.name)
            risky = (
                (field.name in RISKY_TRUE_FIELDS and current is True)
                or (field.name == 'accept_invites' and current == 'auto_trusted')
                or (field.name == 'visibility' and current != 'public')
                or (field.name == 'boss_floor_preset' and bool(current))
                or (field.name == 'invite_friend' and bool(current))
                or (field.name == 'low_rank_preset' and bool(current))
                or (field.name == 'collaborators' and bool(current))
                or (section.name == 'account_switch' and field.name == 'login_id' and bool(current))
                or (field.name == 'on_no_stamina' and current == 'refill_from_stamina_box')
                or (field.name in ('auto_cleanup_on_soul_full', 'auto_preemptive_soul_cleanup') and current is True)
                or (section.name == 'soul_cleanup' and field.name == 'dry_run' and current is False)
                or (section.name == 'dojo' and value.challenge_master and not value.master_dry_run and (
                    field.name == 'challenge_master' or field.name == 'master_dry_run' and current is False
                    or field.name == 'master_preset' and bool(current)))
                or (field.name in ('join_boss', 'challenge_discovered') and current is True)
                or (field.name.endswith('weekday_presets') and any(current))
                or (section.name == 'guild_daily' and (
                    (field.name == 'wish_name' and bool(current))
                    or (field.name == 'gift_scope' and current != 'off' and bool(value.gift_names))
                    or (field.name in ('donate_materials', 'donate_medals', 'donate_jade') and current > 0)))
                or (section.name == 'duel' and field.name == 'mode' and current == 'quick_retreat')
                or (section.name == 'duel' and field.name == 'score_tiers'
                    and any(row.rsplit('|', 1)[-1] == 'quick_retreat' for row in current))
                or (section.name == 'true_orochi' and field.name == 'mode' and current == 'duo')
                or (section.name == 'yokai_seal' and field.name == 'match_mode' and current == 'join')
                or (section.name == 'event_tower' and field.name in ('stamina_budget', 'boss_budget') and current > 0)
                or (section.name == 'event_tower' and field.name.endswith('_preset') and bool(current))
                or (field.name == 'stop_after_floor_10' and current is False)
                or (field.name in ('collect_stamina', 'collect_experience') and current is True)
                or (field.name == 'owned_only' and current is False)
                or (field.name == 'invitations' and current != 'refuse')
                or (field.name == 'strategy' and current in ('auto', 'keep', 'drop'))
                or (field.name == 'fodder' and current != 'off')
                or (field.name == 'buffs' and bool(current))
                or (field.name == 'experience_mode' and current == 'fivefold')
                or (field.name == 'search_mode' and current == 'fivefold')
            )
            if risky:
                key = f'{section.name}.{field.name}'
                warnings.append({'key': key, 'label': key, 'old_value': None,
                                 'new_value': current,
                                 'reason': '此配置允许资源消耗、社交或自动设置操作（包括默认值），需要明确确认。'})
    return warnings


def confirm_account_profiles(previous, updated, confirmed):
    def binding(profile):
        return profile.channel, profile.login_id, profile.server, profile.role, profile.config_file
    if confirmed is not True and any(key not in previous or binding(previous[key]) != binding(profile)
                                     for key, profile in updated.items()):
        raise ValueError('请明确确认允许此设备自动切换到所列账号')


def confirm_emulator_power(confirmed):
    if confirmed is not True:
        raise ValueError('节能操作需由本机管理员核对并确认')


def active_emulator_power(workspace):
    from ..emulator_power import PowerSettings, power_policy_journal

    policy = PowerSettings.read(power_policy_journal(workspace))
    return [f'emulator_power.{name}' for name in (
        'enabled', 'auto_mute_on_start', 'restart_on_frozen', 'restart_on_daemon_hang',
    ) if getattr(policy, name)]


class OperatorOptionsDenied(ValueError):
    pass


def check_operator_overrides(settings: Settings, task: str, times, options) -> None:
    from ..tasks import task_run_settings

    before = {warning['key']: warning['new_value'] for warning in active_safety_warnings(settings, task)}
    effective, _ = task_run_settings(settings, task, times, options=options)
    added = sorted(w['key'] for w in active_safety_warnings(effective, task)
                   if w['key'] not in before or before[w['key']] != w['new_value'])
    if added:
        raise OperatorOptionsDenied('这些任务选项需要本机管理员确认：' + '、'.join(added))


def _config_digest(raw: str) -> str:
    # Text readers in the CLI, worker and console normalize platform line endings.
    normalized = raw.removeprefix('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def approve_config(path: Path, raw: str) -> None:
    atomic_write_text(path.with_name(path.name + '.console-approval'),
                      _config_digest(raw))


def require_config_approval(path: Path, raw: str, settings: Settings, task: str, *, approved_fields=()) -> None:
    warnings = [row for row in active_safety_warnings(settings, task) if row['key'] not in approved_fields]
    if not warnings:
        return
    receipt = path.with_name(path.name + '.console-approval')
    digest = _config_digest(raw)
    if receipt.is_file() and not receipt.is_symlink() and receipt.read_text(encoding='utf-8') == digest:
        return
    keys = ', '.join(warning['key'] for warning in warnings)
    raise ValueError(f'需要在配置编辑器明确确认并保存后运行 (confirmation required): {keys}')
