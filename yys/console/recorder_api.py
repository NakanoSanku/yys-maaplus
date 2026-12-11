"""Local onboarding diagnostics and recorder endpoints."""
from dataclasses import replace
from uuid import uuid4

from fastapi import Body, Depends, HTTPException, Request, Response

from ..paths import within_project
from ..plugins import event_id
from .config_store import validate_toml_text
from .recorder import Recorder


def guided_smoke(service, device_id, payload):
    from .. import smoke
    from .paths import validate_adb_path

    device = service._ensure_device(device_id)
    if not isinstance(payload, dict) or payload != {'serial': device.serial, 'confirm': True} or payload.get('confirm') is not True:
        raise ValueError('请确认对当前模拟器执行一次只读体检')
    if service.pool.get(device.id).status_snapshot()['state'] not in ('idle', 'error'):
        raise ValueError('请等待设备空闲再运行体检')
    path = service._config_path_for(device_id=device.id)
    config = validate_toml_text(service.get_config(device_id=device.id)['raw_toml'], path)
    # The operator explicitly selected this registered device for this read-only invocation.
    # Persistent live-check permissions and the saved config stay scoped to their existing use.
    diagnostic = replace(config, device=replace(config.device, serial=device.serial,
        live_check_serials=(device.serial,), adb_path=str(validate_adb_path(device.adb_path, service.workspace_dir)),
        auto_repair_display=False, auto_start_emulator=False))
    output = within_project(service.workspace_dir / '.maaplus' / 'smoke' / uuid4().hex / 'report.json', service.workspace_dir)
    result = smoke.run(diagnostic, serial=device.serial, navigate=False, cold_start=False, output=output)
    return {'passed': bool(result.get('passed')), 'status': result.get('status', ''), 'error': result.get('error', ''),
            'checks': {name: value.get('status', '') for name, value in result.get('checks', {}).items() if isinstance(value, dict)}}


def register_recorder_routes(app, service, call):
    from .api import require_admin

    recorder = Recorder(service)
    admin = [Depends(require_admin)]
    base = '/api/devices/{device_id}/recordings'
    @app.post('/api/devices/{device_id}/guided-smoke', dependencies=admin)
    def smoke(device_id: str, payload: dict = Body(...)):
        return call(guided_smoke, service, device_id, payload)

    @app.post(base, dependencies=admin)
    def begin(device_id: str):
        return call(recorder.begin, device_id)

    @app.post(base + '/{session_id}/steps', dependencies=admin)
    def step(request: Request, device_id: str, session_id: str, payload: dict = Body(...)):
        request.state.skip_audit = True
        return call(lambda: recorder.record(device_id, session_id, payload,
                                            on_input=lambda: setattr(request.state, 'skip_audit', False)))

    @app.put(base + '/{session_id}/steps/{index}', dependencies=admin)
    def edit(device_id: str, session_id: str, index: int, payload: dict = Body(...)):
        return call(recorder.edit, device_id, session_id, index, payload)

    @app.get(base + '/{session_id}/steps/{index}/{phase}', dependencies=admin)
    def frame(device_id: str, session_id: str, index: int, phase: str):
        with recorder.lock:
            session = call(recorder.get, device_id, session_id)
            if not 0 <= index < len(session.steps) or phase not in ('before', 'after'):
                raise HTTPException(status_code=404, detail='找不到录制帧')
            pixels = getattr(session.steps[index], phase)
            if pixels is None:
                raise HTTPException(status_code=404, detail='未取得稳定后帧')
            return Response(pixels, media_type='image/png', headers={'Cache-Control':'no-store'})

    @app.post(base + '/{session_id}/export', dependencies=admin)
    def export(device_id: str, session_id: str, payload: dict = Body(...)):
        return call(recorder.export, device_id, session_id, payload.get('name'), payload.get('kind'),
                    payload.get('target', 'workspace'))

    @app.get(base + '/{session_id}/exports/{name}', dependencies=admin)
    def download(device_id: str, session_id: str, name: str):
        name = call(event_id, name)
        archive = call(recorder.fixture_zip, device_id, session_id, name)
        return Response(archive, media_type='application/zip', headers={
            'Cache-Control': 'no-store', 'Content-Disposition': f'attachment; filename="{name}.zip"',
        })

    @app.delete(base + '/{session_id}', dependencies=admin)
    def stop(device_id: str, session_id: str):
        with recorder.lock:
            session = call(recorder.get, device_id, session_id)
            if session.recording:
                raise HTTPException(status_code=409, detail='请等待当前实机操作结束')
            del recorder.sessions[session_id]
        return {'ended': True}
