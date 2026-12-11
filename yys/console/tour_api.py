"""Local administrator entry point for a device-scoped visual tour."""

from dataclasses import replace
from typing import Annotated

from fastapi import Body, Depends, Response
from fastapi.responses import FileResponse

from .config_store import validate_toml_text
from .models import new_id
from .paths import validate_adb_path
from .device_input import DeviceInputConflict


def register_tour_routes(app, service, call, require_admin):
    admin = [Depends(require_admin)]

    @app.get('/api/studio/tour-batches', dependencies=admin)
    def list_batches():
        from ..fixture_promotion import batches
        return {'items': call(batches, service.workspace_dir)}

    @app.get('/api/studio/tour-batches/{kind}/{name}/{filename}', dependencies=admin)
    def batch_frame(kind: str, name: str, filename: str):
        from ..fixture_promotion import reviewed_frame
        path = call(reviewed_frame, service.workspace_dir, kind, name, filename)
        return FileResponse(path, media_type='image/png', headers={'Cache-Control': 'no-store'})

    @app.post('/api/studio/tour-promotion', dependencies=admin)
    def validate_promotion(payload: Annotated[dict, Body()]):
        from ..fixture_promotion import promote
        result, archive = call(promote, service.workspace_dir, payload)
        if archive is None:
            return result
        return Response(archive, media_type='application/zip', headers={
            'Content-Disposition': f'attachment; filename="{payload["marker"]}-fixture.zip"',
            'X-YYS-Checked': str(result['checked']), 'X-YYS-Unknown-P95': str(result['unknown_p95_ms']),
        })

    @app.post('/api/devices/{device_id}/capture-tour', dependencies=admin)
    def run_device_tour(device_id: str, payload: Annotated[dict | None, Body()] = None):
        from ..bootstrap import DeviceLeaseBusy
        from ..capture_tour import capture_tour
        from ..paths import within_project

        def run():
            device = service._ensure_device(device_id)
            adb_path = validate_adb_path(device.adb_path, service.workspace_dir)
            path = service._config_path_for(device_id=device.id)
            settings = validate_toml_text(service.get_config(device_id=device.id)['raw_toml'], path)
            settings = replace(settings, device=replace(settings.device, serial=device.serial, adb_path=adb_path))
            tour_id = new_id('tour')
            output = within_project(service.workspace_dir / '.maaplus' / 'capture-tours' / tour_id, service.workspace_dir)
            created = not output.exists()
            try:
                with service.pool.get(device.id).reserve_idle_device():
                    report = capture_tour(settings, serial=device.serial, scenes=(payload or {}).get('scenes', 'all'),
                                          out=output, workspace=service.workspace_dir)
            except DeviceLeaseBusy as error:
                raise DeviceInputConflict(str(error)) from error
            finally:
                if created and output.is_dir() and not any(output.iterdir()):
                    output.rmdir()
            return {'id': tour_id, **report}

        return call(run)
