"""Pairing and local session administration."""
from __future__ import annotations

from .auth import SESSION_COOKIE_NAME, format_pairing_urls
from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import Response
from typing import Any


def register_auth_routes(app, require_admin, _request_is_loopback, _set_session_cookie,
                         resolved_auth, resolved_lan, lan_ips, bind_host, port,
                         active_remote_websockets, discover_private_ipv4_addresses):
    router = APIRouter()

    @router.get('/api/auth/status')
    def get_auth_status(request: Request) -> dict[str, Any]:
        is_local = _request_is_loopback(request)
        paired = True if is_local else resolved_auth.validate_session(request.cookies.get(SESSION_COOKIE_NAME))
        return {
            'lan': resolved_auth.lan_enabled,
            'remote': not is_local,
            'paired': paired,
            'can_admin': is_local,
        }

    @router.post('/api/auth/pair')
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
        addresses = lan_ips or ()
        if resolved_lan and lan_ips is None:
            addresses = discover_private_ipv4_addresses(bind_host=bind_host)
        urls = format_pairing_urls(addresses, port, token)
        return {'lan': resolved_auth.lan_enabled, 'urls': urls, 'session_count': resolved_auth.session_count()}

    @router.get('/api/auth/lan-info', dependencies=[Depends(require_admin)])
    def get_lan_info() -> dict[str, Any]:
        return _lan_info_payload(resolved_auth.pairing_token)

    @router.post('/api/auth/revoke-all', dependencies=[Depends(require_admin)])
    async def revoke_all_sessions() -> dict[str, Any]:
        new_token = resolved_auth.revoke_all()
        for ws in list(active_remote_websockets):
            active_remote_websockets.discard(ws)
            try:
                await ws.close(code=1008)
            except Exception:
                pass
        return _lan_info_payload(new_token)

    app.include_router(router)
