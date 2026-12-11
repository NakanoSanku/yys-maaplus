"""Select fields that must stay pinned to the current device run."""

from dataclasses import replace

from .config_store import validate_toml_text
from .paths import config_path


IDLE_STATES = ('idle', 'error')
HARDWARE_FIELDS = ('serial', 'adb_path', 'enabled', 'safe_mode')
GLOBAL_SECTIONS = {'device', 'engine', 'guards', 'humanization', 'account_switch'}


def same_account(previous, current):
    return previous is not None and current is not None and previous == replace(
        current, name=previous.name, config_file=previous.config_file,
        daily_runtime_limit_minutes=previous.daily_runtime_limit_minutes,
    )


def busy_runs(service):
    """Take a bounded set of current task or maintenance checkpoint bindings."""
    runs = []
    with service._lock:
        for device in service._devices.values():
            worker = service.pool.get(device.id).status_snapshot()
            maintenance = next((item for item in service._queues.get(device.id, ())
                                if item.status == 'maintenance_wait'), None)
            if worker['state'] not in IDLE_STATES or maintenance:
                runs.append((device, worker.get('current_item') or (maintenance.to_dict() if maintenance else {})))
    return runs


def protect_running_profile(service, path, updated):
    sections = set()
    active_device = False
    for device, item in busy_runs(service):
        loaded_paths = {config_path(device.config_file, service.workspace_dir),
                        *(config_path(account.config_file, service.workspace_dir) for account in device.accounts.values())}
        if path not in loaded_paths:
            continue
        active_device = True
        account = device.accounts.get(item.get('account_id'))
        if account:
            configurations = (account.config_file,)
        elif device.accounts and not item:
            configurations = (device.config_file, *(account.config_file for account in device.accounts.values()))
        else:
            configurations = (device.config_file,)
        if not any(config_path(config, service.workspace_dir) == path for config in configurations):
            continue
        sections.update(GLOBAL_SECTIONS)
        task = item.get('task')
        if task:
            sections.add(task)
        if task in ('event_tower', 'monthly'):
            sections.add('plugins')
    if not sections or not path.exists():
        return active_device
    current = validate_toml_text(path.read_text(encoding='utf-8-sig'), path)
    changed = set(current.explicit_keys) ^ set(updated.explicit_keys)
    locked = sorted(key for key in sections if getattr(current, key, None) != getattr(updated, key, None)
                    or any(field.partition('.')[0] == key for field in changed))
    if locked:
        raise ValueError('请先结束当前任务，再修改运行中的配置段落：' + '、'.join(locked))
    return True
