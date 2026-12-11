"""Small, workspace-bound bearer grants for native mobile shortcuts."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import re
from secrets import token_hex, token_urlsafe
from threading import RLock

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response

from ..paths import within_project
from .models import read_json, write_json


PREFIX = 'yysq_'
_TOKEN = re.compile(r'yysq_[A-Za-z0-9_-]{43}\Z')
_ID = r'[A-Za-z0-9_-]{1,96}'
_PRESET_SCOPE = re.compile(r'trigger_preset:(' + _ID + r')\Z')
_PRESET_REQUEST = re.compile('/api/quick/presets/(' + _ID + r')\Z')
_FIXED = {('GET', '/api/quick/status'): 'read_status',
          ('POST', '/api/quick/pause'): 'pause_all', ('POST', '/api/quick/stop'): 'stop_all'}
SCOPED_ROUTES = {*_FIXED, ('POST', '/api/quick/presets/{preset_id}')}
MAX_TTL_HOURS = 90 * 24
MAX_ACTIVE = 80


def presented_bearer(header):
    kind, _, value = (header or '').partition(' ')
    return value.strip() if kind.lower() == 'bearer' and value.strip().startswith(PREFIX) else ''


def request_scope(method, path):
    if method == 'POST' and (match := _PRESET_REQUEST.fullmatch(path)):
        return 'trigger_preset:' + match[1]
    return _FIXED.get((method, path))


class ShortcutTokens:
    def __init__(self, workspace, *, clock=lambda: datetime.now(timezone.utc)):
        self.path = within_project(workspace / '.maaplus/console/shortcuts.json', workspace)
        self.clock = clock
        self._lock = RLock()

    def _read(self):
        if self.path.exists() and (self.path.is_symlink() or self.path.stat().st_size > 128 * 1024):
            raise ValueError('快捷令牌记录无法读取')
        rows = read_json(self.path, {})
        if not isinstance(rows, dict) or len(rows) > MAX_ACTIVE:
            raise ValueError('快捷令牌记录无法读取')
        return rows

    def issue(self, scope, hours, *, device='', account=''):
        if (not isinstance(scope, str)
                or scope not in _FIXED.values() and _PRESET_SCOPE.fullmatch(scope) is None
                or type(hours) is not int or not 1 <= hours <= MAX_TTL_HOURS):
            raise ValueError('请选择有效的权限与过期时间')
        now = self.clock().astimezone(timezone.utc)
        expiry = now + timedelta(hours=hours)
        token = PREFIX + token_urlsafe(32)
        item = {'id': token_hex(8), 'scope': scope, 'device_id': device, 'account_id': account,
                'created_at': now.isoformat(), 'expires_at': expiry.isoformat()}
        with self._lock:
            rows = {saved: row for saved, row in self._read().items() if datetime.fromisoformat(row['expires_at']) > now}
            if len(rows) >= MAX_ACTIVE:
                raise ValueError('已达到快捷令牌数量上限')
            rows[sha256(token.encode('ascii')).hexdigest()] = item
            write_json(self.path, rows)
        return {**item, 'token': token}

    def authorize(self, token, scope):
        if not scope or not _TOKEN.fullmatch(token):
            return None
        with self._lock:
            row = self._read().get(sha256(token.encode('ascii')).hexdigest())
        if row and row['scope'] == scope and self.clock() < datetime.fromisoformat(row['expires_at']):
            return dict(row)
        return None

    def list(self):
        with self._lock:
            return [dict(row) for row in reversed(self._read().values())]

    def revoke(self, identity):
        with self._lock:
            rows = self._read()
            key = next((key for key, row in rows.items() if row['id'] == identity), None)
            if key is None:
                return False
            del rows[key]
            write_json(self.path, rows)
        return True


def register_shortcuts(app, service, tokens, call, require_admin):
    from .mcp_api import fleet_status

    admin = APIRouter(dependencies=[Depends(require_admin)])
    user = APIRouter()

    def grant(request):
        credential = getattr(request.state, 'shortcut', None)
        if credential is None:
            raise HTTPException(401, '请求需要快捷令牌')
        request.state.audit_source = 'shortcut:' + credential['id']
        return credential

    @admin.get('/api/auth/shortcuts')
    def list_shortcuts(response: Response):
        response.headers['Cache-Control'] = 'no-store'
        return {'items': call(tokens.list)}

    @admin.post('/api/auth/shortcuts')
    def issue_shortcut(response: Response, body: dict = Body(...)):
        if body.keys() - {'scope', 'hours', 'device_id', 'account_id'}:
            raise HTTPException(400, '存在无效的令牌参数')
        scope = body.get('scope')
        device_id, account_id = body.get('device_id', ''), body.get('account_id', '')
        if not isinstance(scope, str) or not isinstance(device_id, str) or not isinstance(account_id, str):
            raise HTTPException(400, '请选择有效的权限与设备')
        if match := _PRESET_SCOPE.fullmatch(scope):
            if not any(row['id'] == match[1] for row in service.list_presets()):
                raise HTTPException(404, '任务方案不存在')
            if not re.fullmatch(_ID, device_id):
                raise HTTPException(400, '请选择要运行方案的设备')
            account_id = call(service._account_for, device_id, account_id)
        elif device_id or account_id:
            raise HTTPException(400, '此权限无需选择设备或账号')
        response.headers['Cache-Control'] = 'no-store'
        return call(tokens.issue, scope, body.get('hours'), device=device_id, account=account_id)

    @admin.delete('/api/auth/shortcuts/{token_id}')
    def revoke_shortcut(token_id: str):
        return {'revoked': call(tokens.revoke, token_id)}

    @user.get('/api/quick/status')
    def status(request: Request, response: Response):
        grant(request)
        response.headers['Cache-Control'] = 'no-store'
        return call(fleet_status, service)

    @user.post('/api/quick/presets/{preset_id}')
    def trigger(request: Request, preset_id: str):
        credential = grant(request)
        device_id = credential['device_id']
        device = call(service._ensure_device, device_id)
        if not device.enabled:
            raise HTTPException(409, '设备已禁用')
        rows = call(service.apply_preset, device_id, preset_id, operator=True,
                    account_id=credential['account_id'])
        started = False
        if rows:
            try:
                state = service.start_device(device_id)
                started = state['state'] not in ('idle', 'error', 'maintenance_wait')
            except (OSError, ValueError, RuntimeError):
                # The queue already owns these entries. A mobile retry must not follow a lost write reply.
                pass
        return {'added': len(rows), 'started': started}

    @user.post('/api/quick/pause')
    def pause(request: Request):
        grant(request)
        call(service.pause_all)
        return {'ok': True}

    @user.post('/api/quick/stop')
    def stop(request: Request):
        grant(request)
        call(service.stop_all)
        return {'ok': True}

    app.include_router(admin)
    app.include_router(user)
