"""Thin FastAPI HTTP and WebSocket transport over ConsoleService."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
import re
import sqlite3
from pathlib import Path
from typing import Any, Sequence

from fastapi import Body, Depends, FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import HTTPConnection
from starlette.types import Receive, Scope, Send

from ..assets import web_directory
from ..cloud_sync import CloudConflict
from .. import metrics
from .auth import (
    ADMIN_ONLY_DETAIL,
    LanAuthManager,
    SESSION_COOKIE_NAME,
    SESSION_IDLE_TTL_SECONDS,
    discover_private_ipv4_addresses,
    is_allowed_origin,
    is_loopback_client,
    is_private_ipv4_str,
)
from .backup import BackupApplyError
from .cluster import PEER_PATH
from .device_input import DeviceInputConflict, DeviceInputRateLimited
from .safety import OperatorOptionsDenied
from .shortcuts import SCOPED_ROUTES, ShortcutTokens, presented_bearer, register_shortcuts, request_scope
from .service import ConsoleService, QueueEditConflict


class ListenerTrustedHostMiddleware(TrustedHostMiddleware):
    """Also admit the private local IP of this accepted LAN connection after DHCP changes."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        server = scope.get('server')
        if server and is_private_ipv4_str(server[0]):
            middleware = TrustedHostMiddleware(self.app, [*self.allowed_hosts, server[0]], www_redirect=False)
            await middleware(scope, receive, send)
        else:
            await super().__call__(scope, receive, send)


# All other writes default to administrator-only, including routes added later.
OPERATOR_WRITES = frozenset({
    ('POST', '/api/auth/pair'),
    ('POST', '/api/devices/{device_id}/manual-hold/dismiss'),
    ('POST', '/api/devices/{device_id}/queue'),
    ('POST', '/api/devices/{device_id}/queue/reorder'),
    ('POST', '/api/devices/{device_id}/queue/clear'),
    ('POST', '/api/devices/{device_id}/queue/catch-up'),
    ('POST', '/api/devices/{device_id}/manual-hold/dismiss'),
    ('PATCH', '/api/devices/{device_id}/queue/{item_id}'),
    ('POST', '/api/devices/{device_id}/queue/repeat'),
    ('POST', '/api/devices/{device_id}/queue/end-loops'),
    ('POST', '/api/devices/{device_id}/queue/loop'),
    ('POST', '/api/devices/{device_id}/queue/{item_id}/prioritize'),
    ('POST', '/api/devices/{device_id}/queue/{item_id}/move'),
    ('POST', '/api/devices/{device_id}/queue/{item_id}/retry'),
    ('POST', '/api/devices/{device_id}/queue/{item_id}/remaining'),
    ('DELETE', '/api/devices/{device_id}/queue/{item_id}'),
    ('POST', '/api/presets'), ('DELETE', '/api/presets/{preset_id}'),
    ('POST', '/api/devices/{device_id}/presets/{preset_id}/apply'),
    *(( 'POST', f'/api/devices/{{device_id}}/{action}')
      for action in ('start', 'pause', 'resume', 'stop', 'skip')),
    *(( 'POST', f'/api/global/{action}')
      for action in ('start', 'pause', 'resume', 'stop', 'skip')),
    ('POST', '/api/devices/{device_id}/screenshot/capture'),
    ('POST', '/api/devices/{device_id}/input'),
    ('DELETE', '/api/devices/{device_id}/logs'),
    ('POST', '/api/devices/{device_id}/feedback'),
    ('POST', '/api/schedules'), ('DELETE', '/api/schedules/{rule_id}'),
    ('PATCH', '/api/schedules/{rule_id}/enabled'),
    ('POST', '/api/schedules/{rule_id}/run-now'),
    ('POST', '/api/schedules/missed/clear'),
})


def require_admin(request: Request) -> None:
    if not _request_is_loopback(request):
        raise HTTPException(status_code=403, detail=ADMIN_ONLY_DETAIL)


def require_write_permission(request: HTTPConnection) -> None:
    if request.scope['type'] != 'http':
        return
    route = request.scope['route']
    method = request.scope['method']
    if (method, route.path) == ('POST', PEER_PATH) and getattr(request.state, 'cluster_peer', None) is not None:
        return
    if (method, route.path) in SCOPED_ROUTES and getattr(request.state, 'shortcut', None) is not None:
        return
    if (route.path.startswith('/api/') and method not in ('GET', 'HEAD', 'OPTIONS')
            and (method, route.path) not in OPERATOR_WRITES):
        require_admin(request)


def _default_dist_dir() -> Path:
    return web_directory()


def _request_is_loopback(connection: Request | WebSocket) -> bool:
    client = connection.client
    return is_loopback_client(client.host if client else None)


def _set_session_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(key=SESSION_COOKIE_NAME, value=session_id, httponly=True,
                        samesite='strict', path='/', secure=False,
                        max_age=SESSION_IDLE_TTL_SECONDS)


def create_app(
    service: ConsoleService | None = None,
    *,
    workspace_dir: Path | None = None,
    dist_dir: Path | None = None,
    owns_service: bool | None = None,
    lan: bool = False,
    lan_ips: Sequence[str] | None = None,
    bind_host: str | None = None,
    port: int = 8765,
    auth_manager: LanAuthManager | None = None,
) -> FastAPI:
    """Create the FastAPI application exposing REST, WebSocket, and built SPA UI."""
    if service is None:
        from .discovery import adb_idle_capture, adb_idle_input
        # Idle devices have no task controller; the worker uses ADB under the lease.
        service = ConsoleService(workspace_dir=workspace_dir, idle_capture_fn=adb_idle_capture,
                                 idle_input_fn=adb_idle_input)
        owns_service = True if owns_service is None else owns_service
    resolved_service = service
    should_close_service = (service is None) if owns_service is None else owns_service
    web_dist = (dist_dir or _default_dist_dir()).resolve()
    resolved_lan = bool(auth_manager.lan_enabled) if auth_manager is not None else bool(lan)
    resolved_auth = auth_manager or LanAuthManager(lan=resolved_lan)
    base_allowed_hosts = ['127.0.0.1', 'localhost', '[::1]', 'testserver']
    if resolved_lan:
        extra_hosts = list(lan_ips or ())
        if bind_host:
            stripped = bind_host.strip()
            if stripped not in ('0.0.0.0', '::', '[::]'):
                extra_hosts.append(stripped)
                if ':' in stripped and not stripped.startswith('['):
                    extra_hosts.append(f'[{stripped}]')
        allowed_hosts = list(dict.fromkeys([*base_allowed_hosts, *extra_hosts]))
        if extra_hosts:
            from ipaddress import ip_address
            for host in extra_hosts:
                try:
                    address = ip_address(host.strip('[]'))
                except ValueError:
                    continue
                if address.is_private and not address.is_loopback and not address.is_unspecified:
                    host = f'[{address}]' if address.version == 6 else str(address)
                    resolved_service.notifications.lan_base_url = f'http://{host}:{port}'
                    break
    else:
        allowed_hosts = base_allowed_hosts

    active_remote_websockets: set[WebSocket] = set()
    metrics_mode = os.environ.get('YYS_METRICS', '')
    otlp_endpoint = os.environ.get('YYS_OTLP_ENDPOINT', '')
    otlp_allow_private = os.environ.get('YYS_OTLP_ALLOW_PRIVATE') == '1'
    if metrics_mode not in ('', 'local', 'lan'):
        raise ValueError('YYS_METRICS 请选择 local 或 lan')

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        loop = asyncio.get_running_loop()
        tracer = metrics.otlp_tracing(otlp_endpoint, allow_private=otlp_allow_private) if otlp_endpoint else None
        previous_collector = metrics.active
        previous_service_collector = resolved_service.metrics_collector
        collector = metrics.Metrics(traces=tracer) if metrics_mode or tracer else None
        if collector is not None:
            metrics.active = collector
            resolved_service.metrics_collector = collector
        _app.state.metrics = collector
        resolved_service.broadcaster.attach_loop(loop)
        try:
            yield
        finally:
            resolved_service.broadcaster.attach_loop(None)
            try:
                if should_close_service:
                    await asyncio.to_thread(resolved_service.close)
            finally:
                if metrics.active is collector:
                    metrics.active = previous_collector
                if resolved_service.metrics_collector is collector:
                    resolved_service.metrics_collector = previous_service_collector
                if collector:
                    await asyncio.to_thread(collector.close)

    app = FastAPI(title='YYS MaaPlus Console', lifespan=lifespan,
                  dependencies=[Depends(require_write_permission)])
    app.state.console_service = resolved_service
    app.state.lan_auth = resolved_auth
    app.state.metrics = None
    shortcuts = ShortcutTokens(resolved_service.workspace_dir)

    @app.get('/metrics')
    def prometheus_metrics(request: Request):
        collector = app.state.metrics
        if not metrics_mode or collector is None:
            raise HTTPException(status_code=404, detail='指标导出未启用')
        if not _request_is_loopback(request) and (metrics_mode != 'lan' or not resolved_lan):
            raise HTTPException(status_code=404, detail='指标导出未启用')
        if not _request_is_loopback(request) and not resolved_auth.validate_session(request.cookies.get(SESSION_COOKIE_NAME)):
            raise HTTPException(status_code=403, detail=ADMIN_ONLY_DETAIL)
        return Response(collector.exposition(), media_type='text/plain; version=0.0.4',
                        headers={'Cache-Control': 'no-store'})

    @app.middleware('http')
    async def reject_foreign_origin_and_require_session(request: Request, call_next):
        origin = request.headers.get('origin')
        if not is_allowed_origin(origin, host_header=request.headers.get('host'), lan=resolved_lan,
                                 scheme=request.url.scheme):
            return JSONResponse(status_code=403, content={'detail': 'Foreign origin is not allowed'})

        path = request.url.path
        bearer = presented_bearer(request.headers.get('authorization'))
        if path == PEER_PATH:
            address = request.client.host if request.client else None
            peer = resolved_service.cluster.authorize(address, request.headers.get('x-yys-node'),
                                                       request.headers.get('authorization'))
            if peer is None or (not resolved_lan and not _request_is_loopback(request)):
                return JSONResponse(status_code=401, content={'detail': '请求需要可信同伴令牌'},
                                    headers={'WWW-Authenticate': 'Bearer', 'Cache-Control': 'no-store'})
            request.state.cluster_peer = peer
        elif request.headers.get('x-yys-node') is not None:
            return JSONResponse(status_code=403, content={'detail': '可信同伴仅可访问协作接口'})
        elif bearer:
            expected = request_scope(request.method, path)
            try:
                grant = await asyncio.to_thread(shortcuts.authorize, bearer, expected) if expected else None
            except (OSError, ValueError, TypeError, KeyError):
                grant = None
            if not grant or (not resolved_lan and not _request_is_loopback(request)):
                return JSONResponse(status_code=403, content={'detail': '快捷令牌无权执行此操作'})
            request.state.shortcut = grant
        elif path.startswith('/api/quick/'):
            return JSONResponse(status_code=401, content={'detail': '请求需要快捷令牌'})
        elif (path == '/api' or path.startswith('/api/')) and path not in ('/api/auth/pair', '/api/auth/status'):
            if not _request_is_loopback(request):
                session_id = request.cookies.get(SESSION_COOKIE_NAME)
                if not resolved_auth.validate_session(session_id):
                    return JSONResponse(
                        status_code=401,
                        content={'detail': '未配对或登录已过期，请在电脑端打开配对链接重新配对'},
                    )
        response = await call_next(request)
        from .audit_log import HTTP_ACTIONS, source_from_session
        template = getattr(request.scope.get('route'), 'path', '')
        action = getattr(request.state, 'audit_action', None) or HTTP_ACTIONS.get((request.method, template))
        if action and not getattr(request.state, 'skip_audit', False) and 200 <= response.status_code < 300:
            source = getattr(request.state, 'audit_source', None) or (
                'loopback' if _request_is_loopback(request) else source_from_session(
                    request.cookies.get(SESSION_COOKIE_NAME, '')))
            target = ':'.join(str(value) for key, value in request.path_params.items()
                              if key in ('device_id', 'item_id', 'event_id', 'index', 'vendor', 'preset_id', 'token_id', 'pack_id'))
            try:
                await asyncio.to_thread(resolved_service.audit.record, source, action,
                                        target=target, status=response.status_code)
            except (OSError, ValueError):
                logging.getLogger(__name__).warning('无法写入管理操作审计记录')
        if resolved_lan:
            # Do not cache auth responses or propagate the landing URL's token
            # as a Referer while the SPA is still loading.
            if response.headers.get('Cache-Control') != 'public, max-age=31536000, immutable':
                response.headers['Cache-Control'] = 'no-store'
            response.headers['Referrer-Policy'] = 'no-referrer'
            if path.startswith('/api/') and path != '/api/auth/pair' and not _request_is_loopback(request):
                session_id = request.cookies.get(SESSION_COOKIE_NAME)
                if session_id and resolved_auth.validate_session(session_id, touch=False):
                    # Cookie lifetime must slide with server idle expiry, rather
                    # than signing an active operator out seven days after pairing.
                    _set_session_cookie(response, session_id)
        return response

    if resolved_lan and lan_ips is None:
        app.add_middleware(ListenerTrustedHostMiddleware, allowed_hosts=allowed_hosts)
    else:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    def operator_request(request: Request) -> bool:
        return resolved_lan and not _request_is_loopback(request)

    def _call(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except OperatorOptionsDenied as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError as exc:
            detail = str(exc.args[0]) if exc.args else ''
            labels = {'Unknown device': '模拟器不存在', 'Unknown queue item': '队列项不存在',
                      'Unknown preset': '任务方案不存在', 'Unknown rule': '定时规则不存在'}
            label, _, identifier = detail.partition(': ')
            message = f'{labels[label]}：{identifier}' if label in labels else '请求的记录不存在'
            raise HTTPException(status_code=404, detail=message) from exc
        except (QueueEditConflict, DeviceInputConflict, CloudConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except DeviceInputRateLimited as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except BackupApplyError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except sqlite3.Error as exc:
            logging.getLogger(__name__).warning('执行记录暂时无法读取', exc_info=True)
            raise HTTPException(status_code=503, detail='执行记录暂时不可用，请稍后重试') from exc
        except (ValueError, RuntimeError, TypeError, OSError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    from .routes_auth import register_auth_routes
    register_auth_routes(app, require_admin, _request_is_loopback, _set_session_cookie,
                         resolved_auth, resolved_lan, lan_ips, bind_host, port,
                         active_remote_websockets, discover_private_ipv4_addresses)

    @app.get('/api/health')
    def health() -> dict[str, Any]:
        return {'status': 'ok', 'clients': resolved_service.broadcaster.client_count(),
                **_call(resolved_service.health.sample)}

    @app.get('/api/audit', dependencies=[Depends(require_admin)])
    def audit_log(source: str = '', action: str = '', since: str = '', until: str = '',
                  limit: int = 100, offset: int = 0, format: str = 'json'):
        if format not in ('json', 'jsonl'):
            raise HTTPException(400, '审计导出格式无效')
        page = _call(resolved_service.audit.page, source=source, action=action, since=since, until=until,
                     limit=limit, offset=offset)
        if format == 'jsonl':
            export = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in page['items'])
            return Response(export, media_type='application/x-ndjson',
                            headers={'Content-Disposition': 'attachment; filename="yys-audit.jsonl"',
                                     'Cache-Control': 'no-store'})
        return page

    @app.get('/api/bots', dependencies=[Depends(require_admin)])
    def remote_bot_status():
        return _call(resolved_service.remote_bots.status)

    @app.put('/api/bots/{provider}', dependencies=[Depends(require_admin)])
    def configure_remote_bot(provider: str, payload: dict = Body(...)):
        return _call(resolved_service.remote_bots.configure, provider, payload)

    @app.get('/api/version', dependencies=[Depends(require_admin)])
    def console_version(check: bool = False):
        from ..version_info import release_version
        return _call(release_version, check=check)

    @app.get('/api/snapshot')
    def snapshot() -> dict[str, Any]:
        return resolved_service.snapshot()

    @app.get('/api/tasks')
    def list_tasks() -> dict[str, Any]:
        return {'tasks': resolved_service.list_tasks()}

    @app.post('/api/squads/launch', dependencies=[Depends(require_admin)])
    def launch_squad(payload: Any = Body()):
        return _call(resolved_service.launch_squad, payload)

    from .routes_schedules import register_schedules_routes
    register_schedules_routes(app, resolved_service, _call, require_admin, operator_request)

    from .routes_devices import register_devices_routes
    register_devices_routes(app, resolved_service, _call, require_admin)

    from .routes_queue import register_queue_routes
    register_queue_routes(app, resolved_service, _call, operator_request)

    from .routes_history import register_history_routes
    register_history_routes(app, resolved_service, _call, require_admin, _request_is_loopback)

    from .routes_config import register_config_routes
    register_config_routes(app, resolved_service, _call, require_admin)

    from .routes_backup import register_backup_routes
    register_backup_routes(app, resolved_service, _call, require_admin)

    from .routes_ws import register_ws_routes
    register_ws_routes(app, resolved_service, _request_is_loopback, resolved_auth,
                       resolved_lan, active_remote_websockets)

    from .studio_api import register_studio_routes
    from .roster_audit_api import register_roster_audit
    register_roster_audit(app, resolved_service, _call)
    register_studio_routes(app, resolved_service)
    from .mcp_api import register_mcp_routes
    register_mcp_routes(app, resolved_service)
    from .daily_goals import register_daily_goals
    register_daily_goals(app, resolved_service, _call, require_admin)
    from .roi import register_roi
    register_roi(app, resolved_service, _call)
    register_shortcuts(app, resolved_service, shortcuts, _call, require_admin)
    from .pack_api import register_pack_routes
    register_pack_routes(app, resolved_service, _call, require_admin)
    from .recorder_api import register_recorder_routes
    register_recorder_routes(app, resolved_service, _call)
    from .tour_api import register_tour_routes
    register_tour_routes(app, resolved_service, _call, require_admin)
    from .cluster_api import register_cluster_routes
    register_cluster_routes(app, resolved_service, _call, require_admin)

    @app.get('/')
    @app.get('/{full_path:path}')
    def spa_entry(full_path: str = ''):
        if full_path == 'api' or full_path.startswith('api/'):
            raise HTTPException(status_code=404, detail='API endpoint not found')
        if web_dist.is_dir() and full_path:
            candidate = (web_dist / full_path).resolve()
            if candidate.is_relative_to(web_dist) and candidate.is_file():
                headers = {'Cache-Control': 'public, max-age=31536000, immutable'} if re.fullmatch(
                    r'assets/[^/]+-[A-Za-z0-9_-]{8,}\.(?:js|css|woff2?|svg|png|webp)', full_path) else None
                return FileResponse(candidate, headers=headers)
        index_html = web_dist / 'index.html'
        if index_html.is_file():
            return FileResponse(index_html)
        return JSONResponse(
            status_code=503,
            content={'detail': 'Web console UI is not built yet. Build console/web first.'},
        )

    return app
