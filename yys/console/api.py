"""Thin FastAPI HTTP and WebSocket transport over ConsoleService."""
from __future__ import annotations

import asyncio
from base64 import b64decode
from binascii import Error as Base64Error
from contextlib import asynccontextmanager
import json
import logging
from pathlib import Path
from typing import Any, Literal, Sequence

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import HTTPConnection

from ..bootstrap import ROOT
from .auth import (
    ADMIN_ONLY_DETAIL,
    LanAuthManager,
    SESSION_COOKIE_NAME,
    SESSION_IDLE_TTL_SECONDS,
    discover_private_ipv4_addresses,
    format_pairing_urls,
    is_allowed_origin,
    is_loopback_client,
)
from .backup import LABELS as BACKUP_LABELS, BackupApplyError, MAX_JSON_UPLOAD_BYTES, MAX_UPLOAD_BYTES
from .device_input import DeviceInputConflict, DeviceInputRateLimited, parse_device_input
from .service import ConsoleService, QueueEditConflict


# All other writes default to administrator-only, including routes added later.
OPERATOR_WRITES = frozenset({
    ('POST', '/api/auth/pair'),
    ('POST', '/api/devices/{device_id}/queue'),
    ('POST', '/api/devices/{device_id}/queue/reorder'),
    ('POST', '/api/devices/{device_id}/queue/clear'),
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
    if (route.path.startswith('/api/') and method not in ('GET', 'HEAD', 'OPTIONS')
            and (method, route.path) not in OPERATOR_WRITES):
        require_admin(request)


def _default_dist_dir() -> Path:
    return ROOT / 'console/web/dist'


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
    resolved_lan_ips = (
        list(lan_ips)
        if lan_ips is not None
        else (discover_private_ipv4_addresses(bind_host=bind_host) if resolved_lan else [])
    )

    base_allowed_hosts = ['127.0.0.1', 'localhost', '[::1]', 'testserver']
    if resolved_lan:
        extra_hosts = list(resolved_lan_ips)
        if bind_host:
            stripped = bind_host.strip()
            if stripped not in ('0.0.0.0', '::', '[::]'):
                extra_hosts.append(stripped)
                if ':' in stripped and not stripped.startswith('['):
                    extra_hosts.append(f'[{stripped}]')
        allowed_hosts = list(dict.fromkeys([*base_allowed_hosts, *extra_hosts]))
    else:
        allowed_hosts = base_allowed_hosts

    active_remote_websockets: set[WebSocket] = set()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        loop = asyncio.get_running_loop()
        resolved_service.broadcaster.attach_loop(loop)
        try:
            yield
        finally:
            resolved_service.broadcaster.attach_loop(None)
            if should_close_service:
                await asyncio.to_thread(resolved_service.close)

    app = FastAPI(title='YYS MaaPlus Console', lifespan=lifespan,
                  dependencies=[Depends(require_write_permission)])
    app.state.console_service = resolved_service
    app.state.lan_auth = resolved_auth

    @app.middleware('http')
    async def reject_foreign_origin_and_require_session(request: Request, call_next):
        origin = request.headers.get('origin')
        if not is_allowed_origin(origin, host_header=request.headers.get('host'), lan=resolved_lan,
                                 scheme=request.url.scheme):
            return JSONResponse(status_code=403, content={'detail': 'Foreign origin is not allowed'})

        path = request.url.path
        if (path == '/api' or path.startswith('/api/')) and path not in ('/api/auth/pair', '/api/auth/status'):
            if not _request_is_loopback(request):
                session_id = request.cookies.get(SESSION_COOKIE_NAME)
                if not resolved_auth.validate_session(session_id):
                    return JSONResponse(
                        status_code=401,
                        content={'detail': '未配对或登录已过期，请在电脑端打开配对链接重新配对'},
                    )
        response = await call_next(request)
        if resolved_lan:
            # Do not cache auth responses or propagate the landing URL's token
            # as a Referer while the SPA is still loading.
            response.headers['Cache-Control'] = 'no-store'
            response.headers['Referrer-Policy'] = 'no-referrer'
            if path.startswith('/api/') and path != '/api/auth/pair' and not _request_is_loopback(request):
                session_id = request.cookies.get(SESSION_COOKIE_NAME)
                if session_id and resolved_auth.validate_session(session_id, touch=False):
                    # Cookie lifetime must slide with server idle expiry, rather
                    # than signing an active operator out seven days after pairing.
                    _set_session_cookie(response, session_id)
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    def _call(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (QueueEditConflict, DeviceInputConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except DeviceInputRateLimited as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except BackupApplyError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except (ValueError, RuntimeError, TypeError, OSError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get('/api/auth/status')
    def get_auth_status(request: Request) -> dict[str, Any]:
        is_local = _request_is_loopback(request)
        paired = True if is_local else resolved_auth.validate_session(request.cookies.get(SESSION_COOKIE_NAME))
        return {
            'lan': resolved_auth.lan_enabled,
            'remote': not is_local,
            'paired': paired,
            'can_admin': is_local,
        }

    @app.post('/api/auth/pair')
    def pair_remote_client(
        request: Request,
        response: Response,
        payload: dict[str, Any] = Body(...),
    ) -> dict[str, Any]:
        token = payload.get('token') if isinstance(payload, dict) else None
        client_host = request.client.host if request.client else None
        result = resolved_auth.attempt_pair(token, client_host)
        if not result.ok:
            raise HTTPException(status_code=result.status_code, detail=result.detail)
        assert result.session_id is not None
        _set_session_cookie(response, result.session_id)
        is_local = _request_is_loopback(request)
        return {
            'ok': True,
            'lan': resolved_auth.lan_enabled,
            'remote': not is_local,
            'paired': True,
            'can_admin': is_local,
        }

    def _lan_info_payload(token: str) -> dict[str, Any]:
        urls = format_pairing_urls(resolved_lan_ips, port, token) if resolved_auth.lan_enabled else []
        return {'lan': resolved_auth.lan_enabled, 'urls': urls, 'session_count': resolved_auth.session_count()}

    @app.get('/api/auth/lan-info', dependencies=[Depends(require_admin)])
    def get_lan_info() -> dict[str, Any]:
        return _lan_info_payload(resolved_auth.pairing_token)

    @app.post('/api/auth/revoke-all', dependencies=[Depends(require_admin)])
    async def revoke_all_sessions() -> dict[str, Any]:
        new_token = resolved_auth.revoke_all()
        for ws in list(active_remote_websockets):
            active_remote_websockets.discard(ws)
            try:
                await ws.close(code=1008)
            except Exception:
                pass
        return _lan_info_payload(new_token)

    @app.get('/api/health')
    def health() -> dict[str, Any]:
        return {'status': 'ok', 'clients': resolved_service.broadcaster.client_count()}

    @app.get('/api/snapshot')
    def snapshot() -> dict[str, Any]:
        return resolved_service.snapshot()

    @app.get('/api/tasks')
    def list_tasks() -> dict[str, Any]:
        return {'tasks': resolved_service.list_tasks()}

    @app.get('/api/devices')
    def list_devices() -> dict[str, Any]:
        return {'devices': resolved_service.list_devices()}

    @app.post('/api/devices/discover', dependencies=[Depends(require_admin)])
    def discover(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        adb_path = str(payload.get('adb_path') or 'adb')
        return {'groups': _call(resolved_service.discover, adb_path=adb_path)}

    @app.post('/api/devices', dependencies=[Depends(require_admin)])
    def add_device(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.add_device, payload)

    @app.patch('/api/devices/{device_id}', dependencies=[Depends(require_admin)])
    def update_device(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.update_device, device_id, payload)

    @app.delete('/api/devices/{device_id}', dependencies=[Depends(require_admin)])
    def delete_device(device_id: str) -> dict[str, Any]:
        _call(resolved_service.delete_device, device_id)
        return {'ok': True}

    @app.get('/api/devices/{device_id}/roster-presets')
    def get_roster_presets(device_id: str) -> dict[str, Any]:
        return _call(resolved_service.get_roster_presets, device_id)

    @app.get('/api/devices/{device_id}/task-defaults')
    def get_task_defaults(device_id: str) -> dict[str, Any]:
        return {'defaults': _call(resolved_service.get_task_defaults, device_id)}

    @app.get('/api/devices/{device_id}/queue')
    def get_queue(device_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.get_queue, device_id)}

    @app.get('/api/devices/{device_id}/history')
    def get_device_history(device_id: str, response: Response) -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        return {'items': _call(resolved_service.list_device_history, device_id)}

    @app.get('/api/history/stats')
    def get_history_stats(response: Response, days: Literal['1', '7', '30'] = '7',
                          device_id: str = '') -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.list_history_stats, days=int(days), device_id=device_id)

    @app.post('/api/devices/{device_id}/queue')
    def enqueue(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        item = _call(
            resolved_service.enqueue,
            device_id,
            task=str(payload.get('task') or ''),
            times=payload.get('times'),
            options=payload.get('options'),
        )
        return {'item': item}

    @app.post('/api/devices/{device_id}/queue/reorder')
    def reorder_queue(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        raw_ids = payload.get('ordered_ids')
        if raw_ids is None:
            ordered = []
        elif not isinstance(raw_ids, list):
            raise HTTPException(status_code=400, detail='ordered_ids must be a list')
        else:
            ordered = [str(x) for x in raw_ids]
        return {'items': _call(resolved_service.reorder_queue, device_id, ordered)}

    @app.post('/api/devices/{device_id}/queue/clear')
    def clear_queue(device_id: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        only_finished = bool(payload.get('only_finished', False))
        return {'items': _call(resolved_service.clear_queue, device_id, only_finished=only_finished)}

    @app.post('/api/devices/{device_id}/queue/{item_id}/prioritize')
    def prioritize_queue_item(device_id: str, item_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.prioritize_queue_item, device_id, item_id)}

    @app.post('/api/devices/{device_id}/queue/{item_id}/move')
    def move_queue_item(device_id: str, item_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'items': _call(resolved_service.move_queue_item, device_id, item_id, payload.get('position'))}

    @app.post('/api/devices/{device_id}/queue/{item_id}/retry')
    def retry_queue_item(device_id: str, item_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.retry_queue_item, device_id, item_id)}

    @app.post('/api/devices/{device_id}/queue/{item_id}/remaining')
    def queue_remaining(device_id: str, item_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'item': _call(resolved_service.queue_remaining, device_id, item_id, payload.get('result_id'))}

    @app.patch('/api/devices/{device_id}/queue/{item_id}')
    def update_queue_item(device_id: str, item_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'items': _call(resolved_service.update_queue_item, device_id, item_id, payload)}

    @app.post('/api/devices/{device_id}/queue/repeat')
    def repeat_queue(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'items': _call(resolved_service.repeat_queue, device_id, payload.get('item_ids'),
                               rounds=payload.get('rounds', 1))}

    @app.post('/api/devices/{device_id}/queue/loop')
    def set_queue_loop(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.set_queue_loop, device_id, payload.get('enabled'))

    @app.post('/api/devices/{device_id}/queue/end-loops')
    def end_queue_loops(device_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.end_queue_loops, device_id)}

    @app.delete('/api/devices/{device_id}/queue/{item_id}')
    def remove_queue_item(device_id: str, item_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.remove_queue_item, device_id, item_id)}

    @app.get('/api/presets')
    def list_presets() -> dict[str, Any]:
        return {'presets': resolved_service.list_presets()}

    @app.post('/api/presets')
    def save_preset(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        raw_items = payload.get('items')
        if raw_items is None:
            items = []
        elif not isinstance(raw_items, list):
            raise HTTPException(status_code=400, detail='items must be a list')
        else:
            items = list(raw_items)
        return _call(
            resolved_service.save_preset,
            str(payload.get('name') or ''),
            items,
            preset_id=str(payload.get('id') or ''),
            rounds=payload.get('rounds', 1),
            rest=payload.get('rest', False),
            description=str(payload.get('description') or ''),
        )

    @app.delete('/api/presets/{preset_id}')
    def delete_preset(preset_id: str) -> dict[str, Any]:
        _call(resolved_service.delete_preset, preset_id)
        return {'ok': True}

    @app.post('/api/devices/{device_id}/presets/{preset_id}/apply')
    def apply_preset(device_id: str, preset_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.apply_preset, device_id, preset_id)}

    @app.post('/api/devices/{device_id}/start')
    def start_device(device_id: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        manual_run_id = payload.get('manual_run_id')
        if manual_run_id is not None and (not isinstance(manual_run_id, str) or not manual_run_id):
            raise HTTPException(status_code=400, detail='manual_run_id 必须是运行编号')
        return _call(resolved_service.start_device, device_id, manual_run_id=manual_run_id)

    def _register_device_action(action: str) -> None:
        method_name = f'{action}_device'

        def handler(device_id: str) -> dict[str, Any]:
            return _call(getattr(resolved_service, method_name), device_id)

        app.post(f'/api/devices/{{device_id}}/{action}', name=method_name)(handler)

    for _action in ('pause', 'resume', 'stop', 'skip'):
        _register_device_action(_action)

    @app.post('/api/global/start')
    def start_all() -> dict[str, Any]:
        return {'started': _call(resolved_service.start_all)}

    @app.post('/api/global/pause')
    def pause_all() -> dict[str, Any]:
        resolved_service.pause_all()
        return {'ok': True}

    @app.post('/api/global/resume')
    def resume_all() -> dict[str, Any]:
        resolved_service.resume_all()
        return {'ok': True}

    @app.post('/api/global/stop')
    def stop_all() -> dict[str, Any]:
        resolved_service.stop_all(wait=False)
        return {'ok': True}

    @app.post('/api/global/skip')
    def skip_all() -> dict[str, Any]:
        return {'results': _call(resolved_service.skip_all)}

    @app.post('/api/devices/{device_id}/input')
    def send_device_input(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.send_device_input, device_id, _call(parse_device_input, payload))

    @app.post('/api/devices/{device_id}/screenshot/capture')
    def capture_screenshot(device_id: str, use_task_frame: bool = Query(False),
                           defer_encode: bool = Query(False)) -> dict[str, Any]:
        return _call(resolved_service.capture_screenshot, device_id, use_task_frame=use_task_frame,
                     defer_encode=defer_encode)

    @app.get('/api/devices/{device_id}/screenshot')
    def get_screenshot(device_id: str, preview: bool = Query(False)) -> Response:
        loader = resolved_service.get_screenshot_preview if preview else resolved_service.get_screenshot_png
        image, captured_at = _call(loader, device_id)
        if image is None:
            raise HTTPException(status_code=404, detail='No screenshot available yet')
        return Response(
            content=image,
            media_type='image/jpeg' if preview else 'image/png',
            headers={'Cache-Control': 'no-store', 'X-Captured-At': captured_at},
        )

    @app.get('/api/devices/{device_id}/logs')
    def get_logs(
        device_id: str,
        after_seq: int = Query(0, ge=0),
        limit: int = Query(500, ge=0, le=20000),
        level: str = Query(''),
        task: str = Query(''),
        search: str = Query(''),
        run_id: str = Query(''),
        archive: bool = Query(False),
    ) -> dict[str, Any]:
        entries = _call(
            resolved_service.query_logs,
            device_id,
            after_seq=after_seq,
            limit=limit,
            level=level,
            task=task,
            search=search,
            run_id=run_id,
            archive=archive,
        )
        return {'entries': entries}

    @app.get('/api/devices/{device_id}/logs/failure-images')
    def get_failure_images(device_id: str, run_id: str, report_id: str) -> JSONResponse:
        images = _call(resolved_service.get_failure_images, device_id, run_id, report_id)
        return JSONResponse({'images': images}, headers={'Cache-Control': 'no-store'})

    @app.get('/api/devices/{device_id}/logs/failure-image')
    def get_failure_image(device_id: str, run_id: str, report_id: str, image_index: int | None = Query(None, ge=0)) -> Response:
        path = _call(resolved_service.get_failure_image, device_id, run_id, report_id, image_index)
        missing = HTTPException(status_code=404, detail='没有可预览的故障截图')
        if path is None:
            raise missing
        try:
            image = path.read_bytes()
        except FileNotFoundError as error:
            raise missing from error
        suffix = path.suffix.lower()
        media_type = 'image/jpeg' if suffix in ('.jpg', '.jpeg') else f'image/{suffix[1:]}'
        return Response(image, media_type=media_type,
                        headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})

    @app.get('/api/devices/{device_id}/logs/download')
    def download_logs(
        device_id: str,
        level: str = Query(''),
        task: str = Query(''),
        search: str = Query(''),
        run_id: str = Query(''),
        archive: bool = Query(False),
    ) -> PlainTextResponse:
        text = _call(resolved_service.export_logs, device_id, level=level, task=task, search=search, run_id=run_id,
                     archive=archive)
        headers = {'Content-Disposition': f'attachment; filename="yys-logs-{device_id}.txt"'}
        return PlainTextResponse(content=text, headers=headers)

    @app.delete('/api/devices/{device_id}/logs')
    def clear_logs(device_id: str) -> dict[str, Any]:
        _call(resolved_service.clear_logs, device_id)
        return {'ok': True}

    @app.post('/api/devices/{device_id}/feedback')
    def create_feedback(device_id: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        from .feedback import build_feedback
        description = str(payload.get('description') or '')[:5000]
        return _call(build_feedback, resolved_service, device_id, description)

    @app.get('/api/feedback/{filename}')
    def download_feedback(filename: str) -> FileResponse:
        from .feedback import resolve_feedback_file
        target = _call(resolve_feedback_file, resolved_service.workspace_dir, filename)
        return FileResponse(target, media_type='application/zip', filename=filename)

    @app.get('/api/schedules')
    def list_schedules() -> dict[str, Any]:
        return resolved_service.list_schedules()

    @app.post('/api/schedules')
    def upsert_schedule(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.upsert_schedule, payload)

    @app.patch('/api/schedules/{rule_id}/enabled')
    def set_schedule_enabled(rule_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.set_schedule_enabled, rule_id, payload.get('enabled'))

    @app.delete('/api/schedules/{rule_id}')
    def delete_schedule(rule_id: str) -> dict[str, Any]:
        _call(resolved_service.delete_schedule, rule_id)
        return {'ok': True}

    @app.post('/api/schedules/missed/clear')
    def clear_missed() -> dict[str, Any]:
        resolved_service.clear_missed_schedules()
        return {'ok': True}

    @app.get('/api/config')
    def get_config(device_id: str = Query(''), config_file: str = Query('')) -> dict[str, Any]:
        return _call(resolved_service.get_config, device_id=device_id, config_file=config_file)

    @app.post('/api/config', dependencies=[Depends(require_admin)])
    def save_config(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        raw_toml = payload.get('raw_toml')
        if raw_toml is not None and not isinstance(raw_toml, str):
            raise HTTPException(status_code=400, detail='raw_toml must be a string')
        patch = payload.get('patch')
        if patch is not None and not isinstance(patch, dict):
            raise HTTPException(status_code=400, detail='patch must be an object')
        return _call(
            resolved_service.save_config,
            device_id=str(payload.get('device_id') or ''),
            config_file=str(payload.get('config_file') or ''),
            raw_toml=raw_toml,
            patch=patch,
            confirmed=payload.get('confirmed') is True,
        )

    @app.post('/api/config/from-example', dependencies=[Depends(require_admin)])
    def create_config_from_example(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        config_file = payload.get('config_file')
        if config_file is not None and not isinstance(config_file, str):
            raise HTTPException(status_code=400, detail='config_file must be a string')
        return _call(
            resolved_service.create_config_from_example,
            config_file=config_file or 'config.toml',
        )

    @app.get('/api/notifications', dependencies=[Depends(require_admin)])
    def get_notifications(response: Response) -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.notifications.view)

    @app.put('/api/notifications', dependencies=[Depends(require_admin)])
    def save_notifications(response: Response, payload: Any = Body(default=None)) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail='消息推送设置必须是 JSON 对象')
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.notifications.save, payload)

    @app.post('/api/notifications/test', dependencies=[Depends(require_admin)])
    def test_notification() -> dict[str, Any]:
        return _call(resolved_service.notifications.test)

    @app.get('/api/backup/export', dependencies=[Depends(require_admin)])
    def export_backup(include_secrets: Literal['true', 'false'] = 'false') -> Response:
        content, filename = _call(resolved_service.export_backup, include_secrets=include_secrets == 'true')
        return Response(content, media_type='application/zip', headers={
            'Content-Disposition': f'attachment; filename="{filename}"', 'Cache-Control': 'no-store',
        })

    @app.post('/api/backup/import', dependencies=[Depends(require_admin)])
    async def import_backup(
        request: Request, response: Response, dry_run: bool = False,
        mode: Literal['merge', 'replace'] = 'merge', categories: list[str] | None = Query(None),
    ) -> dict[str, Any]:
        content_type = request.headers.get('content-type', '').split(';', 1)[0].strip().lower()
        if content_type not in ('application/zip', 'application/json'):
            raise HTTPException(status_code=415, detail='请上传 ZIP 备份文件')
        limit = MAX_UPLOAD_BYTES if content_type == 'application/zip' else MAX_JSON_UPLOAD_BYTES
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > limit:
                raise HTTPException(status_code=413, detail='备份 ZIP 超出上传大小限制')
            content.extend(chunk)
        archive = bytes(content)
        if categories == ['']:
            categories = []
        if content_type == 'application/json':
            try:
                payload = json.loads(content)
                if not isinstance(payload, dict) or payload.keys() - {'archive', 'mode', 'categories'}:
                    raise ValueError
                archive = b64decode(payload['archive'], validate=True)
            except (ValueError, TypeError, KeyError, Base64Error, RecursionError):
                raise HTTPException(status_code=400, detail='导入请求需要有效的 Base64 ZIP 备份') from None
            mode = payload.get('mode', mode)
            categories = payload.get('categories', categories)
        response.headers['Cache-Control'] = 'no-store'
        result = await asyncio.to_thread(_call, resolved_service.import_backup, archive,
                                         dry_run=dry_run, mode=mode, categories=categories)
        if not dry_run:
            counts = '，'.join(f'{BACKUP_LABELS[key]}新增 {value["added"]}、覆盖 {value["overwritten"]}、'
                              f'跳过 {value["skipped"]}、移除 {value["removed"]}'
                              for key, value in result['categories'].items() if value['selected'])
            logging.getLogger('uvicorn.error').info('控制台配置导入完成（%s）%s', mode, counts)
        return result

    @app.get('/api/maintenance')
    def get_maintenance() -> dict[str, Any]:
        return _call(resolved_service.cleanup.status)

    @app.put('/api/maintenance', dependencies=[Depends(require_admin)])
    def save_maintenance(payload: Any = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.cleanup.save_settings, payload)

    @app.post('/api/maintenance/run', dependencies=[Depends(require_admin)])
    async def run_maintenance(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        dry_run = payload.get('dry_run', False)
        if not isinstance(dry_run, bool):
            raise HTTPException(status_code=400, detail='dry_run 必须是 true 或 false')
        try:
            return await asyncio.to_thread(resolved_service.cleanup.run_now, dry_run=dry_run)
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get('/api/ui-config')
    def get_ui_config() -> dict[str, Any]:
        return _call(resolved_service.get_ui_config)

    @app.put('/api/ui-config', dependencies=[Depends(require_admin)])
    def save_ui_config(payload: Any = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.save_ui_config, payload)

    @app.websocket('/api/ws')
    async def websocket_endpoint(
        websocket: WebSocket, device_id: str | None = Query(default=None), log_backlog: bool = Query(True),
        compact_progress: bool = Query(False),
    ) -> None:
        origin = websocket.headers.get('origin')
        if not is_allowed_origin(origin, host_header=websocket.headers.get('host'), lan=resolved_lan,
                                 scheme=websocket.url.scheme):
            await websocket.close(code=1008)
            return
        is_remote = not _request_is_loopback(websocket)
        if is_remote:
            session_id = websocket.cookies.get(SESSION_COOKIE_NAME)
            if not resolved_auth.validate_session(session_id):
                await websocket.close(code=1008)
                return
        await websocket.accept()
        if is_remote:
            active_remote_websockets.add(websocket)
        client_id, queue = resolved_service.broadcaster.subscribe(device_id=device_id, compact_progress=compact_progress)
        try:
            async def send_snapshot() -> None:
                # The snapshot waits on the service lock; keep the event loop free meanwhile.
                snapshot = await asyncio.to_thread(resolved_service.snapshot)
                await websocket.send_json({'type': 'snapshot', **snapshot})
                if not log_backlog:
                    return
                ids = [device_id] if device_id else [dev['id'] for dev in snapshot['devices']]
                for dev_id in ids:
                    backlog = resolved_service.log_store.query(dev_id, limit=20000)
                    await websocket.send_json({'type': 'log_backlog', 'device_id': dev_id,
                                               'entries': backlog, 'replace': True})

            await send_snapshot()

            async def _reader() -> None:
                try:
                    while True:
                        msg = await websocket.receive_text()
                        if msg == 'ping':
                            resolved_service.broadcaster.push(queue, {'type': 'pong'})
                except (WebSocketDisconnect, RuntimeError):
                    pass

            reader_task = asyncio.create_task(_reader())
            wait_next: asyncio.Task[Any] | None = None
            try:
                while True:
                    if wait_next is None:
                        wait_next = asyncio.create_task(queue.get())
                    done, _pending = await asyncio.wait(
                        {reader_task, wait_next},
                        timeout=30,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if is_remote and not resolved_auth.validate_session(session_id, touch=False):
                        await websocket.close(code=1008)
                        break
                    if not done:
                        continue
                    if reader_task in done:
                        break
                    event = wait_next.result()
                    wait_next = None
                    if event['type'] == 'resync_required':
                        await send_snapshot()
                    else:
                        await websocket.send_json(event)
            finally:
                reader_task.cancel()
                if wait_next is not None and not wait_next.done():
                    wait_next.cancel()
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            active_remote_websockets.discard(websocket)
            resolved_service.broadcaster.unsubscribe(client_id)

    @app.get('/')
    @app.get('/{full_path:path}')
    def spa_entry(full_path: str = ''):
        if full_path == 'api' or full_path.startswith('api/'):
            raise HTTPException(status_code=404, detail='API endpoint not found')
        if web_dist.is_dir() and full_path:
            candidate = (web_dist / full_path).resolve()
            if candidate.is_relative_to(web_dist) and candidate.is_file():
                return FileResponse(candidate)
        index_html = web_dist / 'index.html'
        if index_html.is_file():
            return FileResponse(index_html)
        return JSONResponse(
            status_code=503,
            content={'detail': 'Web console UI is not built yet. Build console/web first.'},
        )

    return app
