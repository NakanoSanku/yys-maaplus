"""Resolve configured team references against the last read-only account snapshot."""
from datetime import datetime, timedelta, timezone
from dataclasses import fields, is_dataclass
from pathlib import Path
import json
import re

from .persistence import Journal, ROSTER_CATALOG_JOURNAL, device_state_root
from .settings import load, preset_name
from .paths import within_project


def _references(section, options=None, *, task=''):
    if section is None:
        return []
    options = options or {}
    get = section.get if isinstance(section, dict) else lambda key, default=None: getattr(section, key, default)
    value = options.get('team_preset', get('preset') if get('preset_enabled') else False)
    candidates = list(value) if isinstance(value, (tuple, list)) else [value]
    names = section.keys() if isinstance(section, dict) else (f.name for f in fields(section))
    for field in names:
        if field.endswith('_preset') and not ('team_preset' in options and task == 'event_tower'):
            candidates.append(options.get(field, get(field)))
        if field == 'weekday_presets' and options.get('team_preset') is not False:
            candidates.extend(options.get(field, get(field)) or ())
    return list(dict.fromkeys(x for x in candidates if isinstance(x, str) and x.strip()))


def collect_references(settings, plans=(), schedules=(), *, device_id='', account_id='', task=None):
    refs = []
    keys = (f.name for f in fields(settings)) if is_dataclass(settings) else (
        settings.keys() if isinstance(settings, dict) else vars(settings))
    sections = {key: settings[key] if isinstance(settings, dict) else getattr(settings, key) for key in keys}
    def add(key, origin, source, options=None):
        section = sections.get(key)
        if (task and task != key) or not (isinstance(section, dict) and 'preset' in section
                                        or is_dataclass(section) and hasattr(section, 'preset')):
            return
        for name in _references(section, options, task=key):
            refs.append({'task': key, 'origin': origin, 'source': source, 'reference': name})

    for key in sorted(sections):
        add(key, 'config', '设备配置')
    plans = {p['id']: p for p in plans if isinstance(p, dict) and p.get('id')}
    def plan_refs(plan, origin, source):
        for item in plan.get('items', ()):
            if isinstance(item, dict):
                add(item.get('task'), origin, source, item.get('options'))
    for plan in plans.values():
        plan_refs(plan, 'plan', plan.get('name') or plan['id'])
    for rule in schedules:
        if (not isinstance(rule, dict) or (device_id and rule.get('device_id') != device_id)
                or (rule.get('account_id') and rule['account_id'] != account_id)):
            continue
        name = rule.get('name') or rule.get('id') or '定时任务'
        key = rule.get('target_key')
        if rule.get('target_type') in ('plan', 'preset') and key in plans:
            plan_refs(plans[key], 'schedule', name)
        elif rule.get('target_type') == 'task':
            add(key, 'schedule', name, rule.get('options'))
    unique = {tuple(row.items()): row for row in refs}
    return list(unique.values())


def audit_roster(catalog, references, *, now=None):
    now = now or datetime.now(timezone.utc)
    updated = catalog.get('updated_at', '')
    groups = [g for g in catalog.get('groups', ()) if isinstance(g, dict) and isinstance(g.get('name'), str)]
    complete = catalog.get('complete', bool(updated) and all('updated_at' not in g for g in groups))
    conflicts = catalog.get('ambiguous_groups', {})
    rows = []
    for ref in references:
        reference = ref['reference']
        issues = []
        def flag(code, level, message):
            issues.append({'code': code, 'level': level, 'message': message})
        indexed = re.fullmatch(r'([1-8])-([1-4])', reference)
        group_name, _, team_name = reference.partition('/')
        groups_found = [g for index, g in enumerate(groups, 1) if (
            g.get('position', index if complete else None) == int(indexed[1]) if indexed
            else preset_name(g['name']) == preset_name(group_name))]
        observed_conflict = conflicts.get(preset_name(group_name)) if not indexed else None
        if observed_conflict:
            flag('ambiguous_group', 'error', '同名分组超过一个，无法唯一定位')
        elif not updated:
            flag('unsynced', 'warning', '尚未同步式神录，无法核对这支队伍')
        elif not groups_found:
            if complete:
                flag('missing_group', 'error', '已同步目录中没有这个分组')
            else:
                flag('unread_group', 'warning', '该分组尚未完整同步')
        elif len(groups_found) > 1:
            flag('ambiguous_group', 'error', '同名分组超过一个，无法唯一定位')
        else:
            group = groups_found[0]
            entries = group.get('entries')
            positions_known = isinstance(entries, list)
            if not positions_known:
                entries = [{'name': name} for name in group.get('teams', ())]
            matches = [entry for entry in entries if isinstance(entry, dict) and isinstance(entry.get('name'), str)
                       and (entry.get('position') == int(indexed[2]) if indexed
                            else preset_name(entry['name']) == preset_name(team_name))]
            if indexed and not positions_known:
                flag('unread_integrity', 'warning', '旧目录未保留队伍编号，请重新同步')
            elif not matches:
                flag('missing_team', 'error', '已同步分组中没有这支队伍')
            elif len(matches) > 1:
                flag('ambiguous_team', 'error', '同名队伍超过一支，可按分组和队伍编号指定')
            else:
                signal = matches[0].get('integrity')
                if not isinstance(signal, dict):
                    flag('unread_integrity', 'warning', '尚无这支队伍的完整性读数')
                else:
                    if signal.get('missing_souls'):
                        flag('missing_souls', 'error', '游戏预设显示「御魂不全」')
                    if signal.get('empty_slots'):
                        slots = '、'.join(map(str, signal['empty_slots']))
                        flag('empty_slots', 'warning', f'空式神槽位为 {slots}')
                    if signal.get('duplicate_slots'):
                        flag('duplicate_slots', 'warning', '队伍中有相同式神头像，请核对阵容')
        stamp = observed_conflict or (groups_found[0].get('updated_at', updated) if len(groups_found) == 1 else updated)
        if stamp:
            try:
                read_at = datetime.fromisoformat(stamp).astimezone(timezone.utc)
            except (TypeError, ValueError):
                read_at = None
            if read_at is None or now - read_at > timedelta(days=14):
                flag('stale', 'warning', '同步时间无效或距今已超过 14 天')
        level = 'error' if any(i['level'] == 'error' for i in issues) else ('warning' if issues else 'ok')
        rows.append({**ref, 'updated_at': stamp, 'level': level, 'issues': issues})
    return {'updated_at': updated, 'rows': rows, 'errors': sum(r['level'] == 'error' for r in rows),
            'warnings': sum(r['level'] == 'warning' for r in rows)}


def preflight_warnings(settings, task, *, root=None):
    refs = collect_references(settings, task=task)
    if not refs:
        return ()
    try:
        report = audit_roster(Journal(ROSTER_CATALOG_JOURNAL, root).read(), refs)
    except (ValueError, OSError) as exc:
        return (f'队伍预设目录读取失败 · {exc}',)
    return tuple(f"{row['reference']} · {issue['message']}" for row in report['rows'] for issue in row['issues'])


def audit_context(workspace, settings, *, identity='', device_id='', account_id='', plans=(), schedules=()):
    root = device_state_root(workspace, identity, account_id) if identity else within_project(workspace / '.maaplus/state', workspace)
    journal = Journal(ROSTER_CATALOG_JOURNAL, root)
    within_project(journal.path, root)
    refs = collect_references(settings, plans, schedules, device_id=device_id, account_id=account_id)
    return {**audit_roster(journal.read() if refs else {}, refs), 'account_id': account_id, 'device_id': device_id}


def doctor_audits(config, settings, *, workspace, serials=None):
    """Read the same device/account snapshots and saved plans without starting a console or connecting ADB."""
    from .adb import serial_key

    path = Path(config or 'config.toml').resolve()
    use_device_profiles = serials is not None or not path.is_relative_to(workspace)

    def stored(file):
        location = within_project(workspace / '.maaplus/console' / file, workspace)
        return json.loads(location.read_text('utf-8')) if location.is_file() else {}
    plans = stored('queues.json').get('presets', [])
    schedules = stored('schedules.json').get('rules', [])
    contexts = []
    for device in stored('devices.json').get('devices', []):
        if not isinstance(device, dict) or (serials is not None and serial_key(device.get('serial')) not in serials):
            continue
        device_id = device.get('id', '')
        identity = device.get('identity') or device.get('serial', '')
        label = device.get('name') or device_id or identity or '本地配置'
        accounts = device.get('accounts') or {}
        profiles = accounts.items() if isinstance(accounts, dict) and accounts else (('', device),)
        for account, profile in profiles:
            if not isinstance(profile, dict):
                continue
            config_path = within_project(workspace / (profile.get('config_file') or 'config.toml'), workspace)
            if config_path == path:
                profile_settings = settings
            elif use_device_profiles and config_path.is_file():
                profile_settings = load(config_path)
            else:
                continue
            if profile_settings is not None:
                contexts.append((profile_settings, identity, device_id, account, label))
    if not contexts and settings is not None and (serials is None or serial_key(settings.device.serial) in serials):
        contexts.append((settings, settings.device.serial, '', '', settings.device.serial or '本地配置'))
    for profile_settings, identity, device_id, account, label in contexts:
        yield {**audit_context(workspace, profile_settings, identity=identity, device_id=device_id, account_id=account,
                               plans=plans, schedules=schedules if device_id else ()), 'device_name': label}
