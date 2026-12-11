"""Archived runs, journals and historical statistics."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from typing import Any, Literal
import asyncio


def register_history_routes(app, resolved_service, _call, require_admin,
                            _request_is_loopback):
    router = APIRouter()

    @router.get('/api/devices/{device_id}/history')
    def get_device_history(device_id: str, response: Response) -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        return {'items': _call(resolved_service.list_device_history, device_id)}

    @router.get('/api/devices/{device_id}/journals/pending', dependencies=[Depends(require_admin)])
    def get_pending_journals(device_id: str, response: Response, account_id: str = '') -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        return {'items': _call(resolved_service.list_pending_journals, device_id, account_id)}

    @router.post('/api/devices/{device_id}/journals/pending', dependencies=[Depends(require_admin)])
    def resolve_pending_journal(device_id: str, response: Response, payload: Any = Body(), account_id: str = ''):
        if not isinstance(payload, dict) or payload.keys() != {'journal', 'entry', 'revision', 'outcome', 'confirm'}:
            raise HTTPException(status_code=400, detail='请提交完整的核对记录与确认')
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.resolve_pending_journal, device_id, account_id, **payload)

    @router.get('/api/runs/{run_id}/replay-bundle')
    async def get_replay_bundle(request: Request, run_id: str, device_id: str = '', inline: bool = False) -> Response:
        from ..replay_bundle import html_for, read_frames, replay_content_policy
        from .history import resolve_run_directory

        def build_replay():
            if device_id or not _request_is_loopback(request):
                if not device_id or not resolved_service._owns_run(device_id, run_id):
                    raise HTTPException(status_code=404, detail='找不到该运行')
            directory = resolve_run_directory(resolved_service.workspace_dir, run_id)
            if directory is None:
                raise HTTPException(status_code=404, detail='找不到该运行')
            return html_for(read_frames(directory))

        html = await asyncio.to_thread(_call, build_replay)
        return Response(html, media_type='text/html', headers={
            'Content-Disposition': ('inline' if inline else 'attachment') + '; filename="replay.html"',
            'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
            'Content-Security-Policy': replay_content_policy() + "; frame-ancestors 'self'",
        })

    @router.get('/api/history')
    def get_history(response: Response, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                    task: str = '', device_id: str = '', queue_only: bool = False, reason: str = '') -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        if queue_only:
            return {'items': _call(resolved_service.queue_history_page, limit=limit, offset=offset,
                                   device_id=device_id, task=task, reason=reason)}
        return {'items': _call(resolved_service.list_history, limit=limit, offset=offset, task=task, device_id=device_id)}

    @router.get('/api/stats/anomalies')
    def get_anomalies(days: int = Query(7, ge=1, le=365), device_id: str = '') -> dict[str, Any]:
        return _call(resolved_service.list_anomalies, days=days, device_id=device_id)

    @router.get('/api/history/stats')
    def get_history_stats(response: Response, days: Literal['1', '7', '30'] = '7',
                          device_id: str = '') -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.list_history_stats, days=int(days), device_id=device_id)

    app.include_router(router)
