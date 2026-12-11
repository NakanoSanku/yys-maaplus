"""Queue edits, presets and playback controls."""
from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Request
from typing import Any


def register_queue_routes(app, resolved_service, _call, operator_request):
    router = APIRouter()

    @router.get('/api/devices/{device_id}/queue')
    def get_queue(device_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.get_queue, device_id)}

    @router.post('/api/devices/{device_id}/queue')
    def enqueue(request: Request, device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        item = _call(
            resolved_service.enqueue,
            device_id,
            task=str(payload.get('task') or ''),
            times=payload.get('times'),
            options=payload.get('options'), account_id=payload.get('account_id') or '', operator=operator_request(request),
            priority=payload.get('priority'), window_end_hhmm=payload.get('window_end_hhmm', ''),
            deadline_minutes=payload.get('deadline_minutes'),
        )
        return {'item': item}

    @router.post('/api/devices/{device_id}/queue/reorder')
    def reorder_queue(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        raw_ids = payload.get('ordered_ids')
        if raw_ids is None:
            ordered = []
        elif not isinstance(raw_ids, list):
            raise HTTPException(status_code=400, detail='ordered_ids must be a list')
        else:
            ordered = [str(x) for x in raw_ids]
        return {'items': _call(resolved_service.reorder_queue, device_id, ordered)}

    @router.post('/api/devices/{device_id}/queue/clear')
    def clear_queue(device_id: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        only_finished = bool(payload.get('only_finished', False))
        return {'items': _call(resolved_service.clear_queue, device_id, only_finished=only_finished)}

    @router.post('/api/devices/{device_id}/queue/{item_id}/prioritize')
    def prioritize_queue_item(device_id: str, item_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.prioritize_queue_item, device_id, item_id)}

    @router.post('/api/devices/{device_id}/queue/{item_id}/move')
    def move_queue_item(device_id: str, item_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'items': _call(resolved_service.move_queue_item, device_id, item_id, payload.get('position'))}

    @router.post('/api/devices/{device_id}/queue/{item_id}/retry')
    def retry_queue_item(device_id: str, item_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.retry_queue_item, device_id, item_id)}

    @router.post('/api/devices/{device_id}/queue/{item_id}/remaining')
    def queue_remaining(device_id: str, item_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'item': _call(resolved_service.queue_remaining, device_id, item_id, payload.get('result_id'))}

    @router.patch('/api/devices/{device_id}/queue/{item_id}')
    def update_queue_item(request: Request, device_id: str, item_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'items': _call(resolved_service.update_queue_item, device_id, item_id, payload, operator=operator_request(request))}

    @router.post('/api/devices/{device_id}/queue/repeat')
    def repeat_queue(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {'items': _call(resolved_service.repeat_queue, device_id, payload.get('item_ids'),
                               rounds=payload.get('rounds', 1))}

    @router.post('/api/devices/{device_id}/queue/loop')
    def set_queue_loop(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return _call(resolved_service.set_queue_loop, device_id, payload.get('enabled'))

    @router.post('/api/devices/{device_id}/queue/end-loops')
    def end_queue_loops(device_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.end_queue_loops, device_id)}

    @router.delete('/api/devices/{device_id}/queue/{item_id}')
    def remove_queue_item(device_id: str, item_id: str) -> dict[str, Any]:
        return {'items': _call(resolved_service.remove_queue_item, device_id, item_id)}

    @router.get('/api/presets')
    def list_presets() -> dict[str, Any]:
        return {'presets': resolved_service.list_presets()}

    @router.post('/api/presets')
    def save_preset(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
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
            description=str(payload.get('description') or ''), operator=operator_request(request),
            on_no_stamina=payload.get('on_no_stamina'), on_task_failed=payload.get('on_task_failed'),
            max_stamina_budget=payload.get('max_stamina_budget'),
        )

    @router.delete('/api/presets/{preset_id}')
    def delete_preset(preset_id: str) -> dict[str, Any]:
        _call(resolved_service.delete_preset, preset_id)
        return {'ok': True}

    @router.post('/api/devices/{device_id}/presets/{preset_id}/apply')
    def apply_preset(request: Request, device_id: str, preset_id: str, account_id: str = '',
                     payload: dict[str, Any] | None = Body(None)) -> dict[str, Any]:
        account = (payload or {}).get('account_id', account_id)
        return {'items': _call(resolved_service.apply_preset, device_id, preset_id, account_id=account,
                               operator=operator_request(request))}

    @router.post('/api/devices/{device_id}/start')
    def start_device(device_id: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        manual_run_id = payload.get('manual_run_id')
        if manual_run_id is not None and (not isinstance(manual_run_id, str) or not manual_run_id):
            raise HTTPException(status_code=400, detail='manual_run_id 必须是运行编号')
        return _call(resolved_service.start_device, device_id, manual_run_id=manual_run_id)

    @router.post('/api/devices/{device_id}/manual-hold/dismiss')
    def dismiss_manual_hold(device_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, bool]:
        run_id = payload.get('manual_run_id')
        if not isinstance(run_id, str) or not run_id:
            raise HTTPException(status_code=400, detail='请选择要解除的挂起记录')
        return _call(resolved_service.dismiss_manual_hold, device_id, run_id)

    def _register_device_action(action: str) -> None:
        method_name = f'{action}_device'

        def handler(device_id: str) -> dict[str, Any]:
            return _call(getattr(resolved_service, method_name), device_id)

        router.post(f'/api/devices/{{device_id}}/{action}', name=method_name)(handler)

    for _action in ('pause', 'resume', 'stop', 'skip'):
        _register_device_action(_action)

    @router.post('/api/global/start')
    def start_all() -> dict[str, Any]:
        return {'started': _call(resolved_service.start_all)}

    @router.post('/api/global/pause')
    def pause_all() -> dict[str, Any]:
        resolved_service.pause_all()
        return {'ok': True}

    @router.post('/api/global/resume')
    def resume_all() -> dict[str, Any]:
        resolved_service.resume_all()
        return {'ok': True}

    @router.post('/api/global/stop')
    def stop_all() -> dict[str, Any]:
        resolved_service.stop_all(wait=False)
        return {'ok': True}

    @router.post('/api/global/skip')
    def skip_all() -> dict[str, Any]:
        return {'results': _call(resolved_service.skip_all)}

    app.include_router(router)
