"""Device settings, screen controls and logs."""
from __future__ import annotations

from .device_input import parse_device_input
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from typing import Any, Literal


def register_devices_routes(app, resolved_service, _call, require_admin):
    router = APIRouter()

    @router.get('/api/devices')
    def list_devices() -> dict[str, Any]:
        return {'devices': resolved_service.list_devices()}

    @router.get('/api/emulators', dependencies=[Depends(require_admin)])
    def installed_emulators() -> dict:
        from ..emulators import inventory
        return {'instances': [row.view() for _, row in _call(inventory)]}

    @router.post('/api/emulators/windows', dependencies=[Depends(require_admin)])
    def emulator_windows(payload: Any = Body()):
        from ..window_manager import configure_windows
        if not isinstance(payload, dict) or payload.keys() - {'layout', 'mute'}:
            raise HTTPException(status_code=400, detail='模拟器窗口选项无效')
        return _call(configure_windows, resolved_service.list_devices(), **payload)

    @router.get('/api/emulators/power', dependencies=[Depends(require_admin)])
    def emulator_power_settings():
        from dataclasses import asdict
        return asdict(_call(resolved_service.pool.power.settings))

    @router.put('/api/emulators/power', dependencies=[Depends(require_admin)])
    def save_emulator_power(payload: Any = Body()):
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail='节能设置格式无效')
        return _call(resolved_service.pool.power.configure,
                     {key: value for key, value in payload.items() if key != 'confirm'}, confirm=payload.get('confirm'))

    @router.get('/api/emulators/power/standby', dependencies=[Depends(require_admin)])
    def stale_emulator_standby():
        return {'items': _call(resolved_service.pool.power.stale_standby, resolved_service.list_devices())}

    @router.delete('/api/emulators/power/standby/{device_id}', dependencies=[Depends(require_admin)])
    def clear_emulator_standby(device_id: str, confirm: bool = False):
        with resolved_service._lifecycle_lock:
            removed = _call(resolved_service.pool.power.clear_stale_standby,
                            device_id, resolved_service.list_devices(), confirm=confirm)
        return {'removed': removed}

    @router.post('/api/emulators/{vendor}/{index}/launch', dependencies=[Depends(require_admin)])
    def launch_emulator(vendor: str, index: int, payload: dict = Body(default={})) -> dict:
        from ..emulators import inventory
        with resolved_service._lifecycle_lock:
            candidates = [(a, r) for a, r in _call(inventory) if r.vendor == vendor and r.index == index]
            if len(candidates) != 1:
                raise HTTPException(status_code=404, detail='未找到唯一匹配的本机模拟器')
            adapter, instance = candidates[0]
            if not instance.running:
                _call(adapter.launch, index, headless=payload.get('headless') is True)
            resolved_service.pool.power.mute_on_launch(adapter, instance)
        return {'accepted': True, 'instance': instance.view()}

    @router.post('/api/devices/discover', dependencies=[Depends(require_admin)])
    def discover(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        adb_path = str(payload.get('adb_path') or 'adb')
        return {'groups': _call(resolved_service.discover, adb_path=adb_path)}

    @router.post('/api/devices', dependencies=[Depends(require_admin)])
    def add_device(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.add_device, payload)

    @router.patch('/api/devices/{device_id}', dependencies=[Depends(require_admin)])
    def update_device(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.update_device, device_id, payload)

    @router.delete('/api/devices/{device_id}', dependencies=[Depends(require_admin)])
    def delete_device(device_id: str) -> dict[str, Any]:
        _call(resolved_service.delete_device, device_id)
        return {'ok': True}

    @router.get('/api/devices/{device_id}/roster-presets')
    def get_roster_presets(device_id: str, account_id: str = '') -> dict[str, Any]:
        return _call(resolved_service.get_roster_presets, device_id, account_id)

    @router.get('/api/devices/{device_id}/task-defaults')
    def get_task_defaults(device_id: str, account_id: str = '') -> dict[str, Any]:
        return {'defaults': _call(resolved_service.get_task_defaults, device_id, account_id)}

    @router.post('/api/devices/{device_id}/input')
    def send_device_input(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.send_device_input, device_id, _call(parse_device_input, payload))

    @router.post('/api/devices/{device_id}/calibrate-courtyard', dependencies=[Depends(require_admin)])
    def calibrate_courtyard(device_id: str, account_id: str = '') -> dict[str, Any]:
        worker = _call(resolved_service.pool.get, device_id)
        return _call(worker.calibrate_courtyard, account_id) if account_id else _call(worker.calibrate_courtyard)

    @router.post('/api/devices/{device_id}/screenshot/capture')
    def capture_screenshot(device_id: str, use_task_frame: bool = Query(False),
                           defer_encode: bool = Query(False)) -> dict[str, Any]:
        return _call(resolved_service.capture_screenshot, device_id, use_task_frame=use_task_frame,
                     defer_encode=defer_encode)

    @router.get('/api/devices/{device_id}/screenshot')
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

    @router.get('/api/devices/{device_id}/logs')
    def get_logs(
        device_id: str,
        after_seq: int = Query(0, ge=0),
        limit: int = Query(500, ge=0, le=20000),
        kind: Literal['', 'step'] = Query(''),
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
            kind=kind,
            limit=limit,
            level=level,
            task=task,
            search=search,
            run_id=run_id,
            archive=archive,
        )
        return {'entries': entries}

    @router.get('/api/devices/{device_id}/logs/failure-images')
    def get_failure_images(device_id: str, run_id: str, report_id: str) -> JSONResponse:
        images = _call(resolved_service.get_failure_images, device_id, run_id, report_id)
        return JSONResponse({'images': images}, headers={'Cache-Control': 'no-store'})

    @router.get('/api/devices/{device_id}/logs/failure-image')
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

    @router.get('/api/devices/{device_id}/logs/download')
    def download_logs(
        device_id: str,
        level: str = Query(''),
        task: str = Query(''),
        search: str = Query(''),
        run_id: str = Query(''),
        archive: bool = Query(False),
        kind: Literal['', 'step'] = Query(''),
    ) -> PlainTextResponse:
        text = _call(resolved_service.export_logs, device_id, level=level, task=task, search=search, run_id=run_id,
                     archive=archive, kind=kind)
        headers = {'Content-Disposition': f'attachment; filename="yys-logs-{device_id}.txt"'}
        return PlainTextResponse(content=text, headers=headers)

    @router.delete('/api/devices/{device_id}/logs')
    def clear_logs(device_id: str) -> dict[str, Any]:
        _call(resolved_service.clear_logs, device_id)
        return {'ok': True}

    @router.post('/api/devices/{device_id}/feedback')
    def create_feedback(device_id: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        from .feedback import build_feedback
        description = str(payload.get('description') or '')[:5000]
        return _call(build_feedback, resolved_service, device_id, description)

    @router.get('/api/feedback/{filename}')
    def download_feedback(filename: str) -> FileResponse:
        from .feedback import resolve_feedback_file
        target = _call(resolve_feedback_file, resolved_service.workspace_dir, filename)
        return FileResponse(target, media_type='application/zip', filename=filename)

    app.include_router(router)
