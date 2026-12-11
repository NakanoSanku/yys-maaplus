"""Task configuration and local maintenance."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from typing import Any
import asyncio


def register_config_routes(app, resolved_service, _call, require_admin):
    router = APIRouter()

    @router.get('/api/config')
    def get_config(device_id: str = Query(''), config_file: str = Query('')) -> dict[str, Any]:
        return _call(resolved_service.get_config, device_id=device_id, config_file=config_file)

    @router.get('/api/plugins/events/{event_id}', dependencies=[Depends(require_admin)])
    def inspect_event(event_id: str) -> dict[str, Any]:
        from ..plugins import EventStore
        return _call(EventStore(resolved_service.workspace_dir).load, event_id).overview()

    @router.put('/api/plugins/events/{event_id}', dependencies=[Depends(require_admin)])
    def upload_event(event_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        from ..plugins import EventStore
        return _call(EventStore(resolved_service.workspace_dir).install, event_id, payload)

    @router.post('/api/plugins/events/{event_id}/approve', dependencies=[Depends(require_admin)])
    def approve_event(event_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        from ..plugins import EventStore
        return _call(EventStore(resolved_service.workspace_dir).approve, event_id, payload.get('digest'))

    @router.get('/api/config/backup', dependencies=[Depends(require_admin)])
    def get_config_backup(device_id: str = Query(''), config_file: str = Query('')) -> dict[str, Any]:
        return _call(resolved_service.get_config, device_id=device_id, config_file=config_file, backup=True)

    @router.get('/api/stats/daily-digest')
    def daily_digest(device_id: str, account_id: str = '') -> dict:
        return _call(resolved_service.resource_digest, device_id, account_id=account_id)

    @router.get('/api/config/profiles')
    def config_profiles() -> dict:
        from ..profiles import profiles
        return {'profiles': profiles()}

    @router.post('/api/config/apply-profile', dependencies=[Depends(require_admin)])
    def apply_profile(request: Request, payload: dict = Body(...)) -> dict:
        result = _call(resolved_service.apply_config_profile, payload.get('profile'),
                     config_file=str(payload.get('config_file') or ''), device_id=str(payload.get('device_id') or ''),
                     dry_run=payload.get('dry_run') is not False, confirmed=payload.get('confirmed') is True)
        request.state.skip_audit = not result['saved']
        return result

    @router.post('/api/config', dependencies=[Depends(require_admin)])
    def save_config(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        raw_toml = payload.get('raw_toml')
        if raw_toml is not None and not isinstance(raw_toml, str):
            raise HTTPException(status_code=400, detail='raw_toml must be a string')
        patch = payload.get('patch')
        if patch is not None and not isinstance(patch, dict):
            raise HTTPException(status_code=400, detail='patch must be an object')
        result = _call(
            resolved_service.save_config,
            device_id=str(payload.get('device_id') or ''),
            config_file=str(payload.get('config_file') or ''),
            raw_toml=raw_toml,
            patch=patch,
            confirmed=payload.get('confirmed') is True,
        )
        if payload.get('confirmed') is True and result.get('saved'):
            request.state.audit_action = 'config.approve'
        request.state.skip_audit = not result['saved']
        return result

    @router.post('/api/config/from-example', dependencies=[Depends(require_admin)])
    def create_config_from_example(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        config_file = payload.get('config_file')
        if config_file is not None and not isinstance(config_file, str):
            raise HTTPException(status_code=400, detail='config_file must be a string')
        return _call(
            resolved_service.create_config_from_example,
            config_file=config_file or 'config.toml',
        )

    @router.get('/api/maintenance')
    def get_maintenance() -> dict[str, Any]:
        return _call(resolved_service.cleanup.status)

    @router.put('/api/maintenance', dependencies=[Depends(require_admin)])
    def save_maintenance(payload: Any = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.cleanup.save_settings, payload)

    @router.post('/api/maintenance/run', dependencies=[Depends(require_admin)])
    async def run_maintenance(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        dry_run = payload.get('dry_run', False)
        if not isinstance(dry_run, bool):
            raise HTTPException(status_code=400, detail='dry_run 必须是 true 或 false')
        try:
            return await asyncio.to_thread(resolved_service.cleanup.run_now, dry_run=dry_run)
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.get('/api/ui-config')
    def get_ui_config() -> dict[str, Any]:
        return _call(resolved_service.get_ui_config)

    @router.put('/api/ui-config', dependencies=[Depends(require_admin)])
    def save_ui_config(payload: Any = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.save_ui_config, payload)

    app.include_router(router)
