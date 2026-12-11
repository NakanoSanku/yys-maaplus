"""Schedule maintenance and guild calendars."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Request
from typing import Any


def register_schedules_routes(app, resolved_service, _call, require_admin,
                              operator_request):
    router = APIRouter()

    @router.post('/api/schedules/guild-week', dependencies=[Depends(require_admin)])
    def guild_week(request: Request, payload: Any = Body()):
        result = _call(resolved_service.configure_guild_week, payload)
        request.state.skip_audit = not result['applied']
        return result

    @router.get('/api/schedules')
    def list_schedules() -> dict[str, Any]:
        return resolved_service.list_schedules()

    @router.post('/api/schedules')
    def upsert_schedule(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.upsert_schedule, payload, operator=operator_request(request))

    @router.patch('/api/schedules/{rule_id}/enabled')
    def set_schedule_enabled(request: Request, rule_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.set_schedule_enabled, rule_id, payload.get('enabled'), operator=operator_request(request))

    @router.post('/api/schedules/{rule_id}/run-now')
    def run_schedule_now(request: Request, rule_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        _call(resolved_service.run_schedule_now, rule_id, payload.get('next_run_at'), operator=operator_request(request))
        return {'ok': True}

    @router.delete('/api/schedules/{rule_id}')
    def delete_schedule(rule_id: str) -> dict[str, Any]:
        _call(resolved_service.delete_schedule, rule_id)
        return {'ok': True}

    @router.post('/api/schedules/missed/clear')
    def clear_missed() -> dict[str, Any]:
        resolved_service.clear_missed_schedules()
        return {'ok': True}

    app.include_router(router)
