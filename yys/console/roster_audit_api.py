"""Account-scoped, read-only pre-battle roster reports."""
from ..roster_audit import audit_context
from ..settings import load
from .paths import config_path


def register_roster_audit(app, service, call):
    def report(device_id, account_id):
        device = service._ensure_device(device_id)
        account = service._account_for(device_id, account_id)
        profile = device.accounts[account] if account else device
        settings = load(config_path(profile.config_file, service.workspace_dir))
        return audit_context(service.workspace_dir, settings, identity=device.identity or device.serial,
                             device_id=device_id, account_id=account, plans=service.list_presets(),
                             schedules=service.scheduler.list_state()['rules'])

    @app.get('/api/devices/{device_id}/roster-audit')
    def get_roster_audit(device_id: str, account_id: str = ''):
        return call(report, device_id, account_id)
