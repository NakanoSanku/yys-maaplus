"""Read-only run inspection and locally administered console tools."""
from fastapi import Body, Depends, HTTPException, Request, Response

from ..paths import within_project
from ..replay_bundle import frame_metadata, frame_webp, read_directory_frame, read_frames
from .history import resolve_run_directory
from .models import read_json


def register_studio_routes(app, service):
    from .api import _request_is_loopback, require_admin
    from . import studio_tools as studio
    from ..plugins import EventStore

    admin = [Depends(require_admin)]
    events = EventStore(service.workspace_dir)

    def call(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except KeyError as exc:
            raise HTTPException(404, '未找到指定记录') from exc
        except (ValueError, RuntimeError, TypeError, OSError) as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get('/api/devices/{device_id}/skin-profile', dependencies=admin)
    def skin(device_id: str, account_id: str = ''):
        return call(studio.skin_profile, service, device_id, account_id)

    @app.put('/api/devices/{device_id}/skin-profile', dependencies=admin)
    def save_skin(device_id: str, payload: dict = Body(...), account_id: str = ''):
        return call(studio.skin_profile, service, device_id, account_id, payload=payload)

    @app.delete('/api/devices/{device_id}/skin-profile', dependencies=admin)
    def clear_skin(device_id: str, label: str, account_id: str = ''):
        return call(studio.skin_profile, service, device_id, account_id, remove=label)

    @app.post('/api/devices/{device_id}/skin-profile/test-frame', dependencies=admin)
    def test_skin(device_id: str, label: str, account_id: str = ''):
        return call(studio.skin_test, service, device_id, account_id, label)

    @app.post('/api/config/profiles', dependencies=admin)
    def import_profile(payload: dict = Body(...)):
        return call(studio.config_change, service, payload, migrate=False)

    @app.post('/api/config/migrate', dependencies=admin)
    def migrate_config(payload: dict = Body(...)):
        return call(studio.config_change, service, payload, migrate=True)

    @app.get('/api/accounts/matrix', dependencies=admin)
    def account_matrix():
        from .studio_devices import matrix
        return call(matrix, service)

    @app.get('/api/devices/{device_id}/diagnostics', dependencies=admin)
    def diagnostics(device_id: str):
        from .studio_devices import diagnose
        return call(diagnose, service, device_id)

    @app.post('/api/devices/{device_id}/repair-display', dependencies=admin)
    def repair_display(device_id: str):
        from .studio_devices import repair
        return call(repair, service, device_id, 'display')

    @app.post('/api/devices/{device_id}/repair-adb', dependencies=admin)
    def repair_adb(device_id: str):
        from .studio_devices import repair
        return call(repair, service, device_id, 'adb')

    @app.post('/api/emulators/{vendor}/{index}/repair-display', dependencies=admin)
    def instance_display(vendor: str, index: int):
        from .studio_devices import repair_instance_display
        return call(repair_instance_display, service, vendor, index)

    @app.post('/api/emulators/{vendor}/{index}/stop', dependencies=admin)
    def stop(vendor: str, index: int):
        from .studio_devices import control
        return call(control, service, vendor, index, 'stop')

    @app.post('/api/emulators/{vendor}/{index}/restart', dependencies=admin)
    def restart(vendor: str, index: int):
        from .studio_devices import control
        return call(control, service, vendor, index, 'restart')

    @app.post('/api/emulators/{vendor}/{index}/hide', dependencies=admin)
    def hide(vendor: str, index: int):
        from .studio_devices import control
        return call(control, service, vendor, index, 'hide')

    @app.get('/api/plugins/events', dependencies=admin)
    def event_catalog():
        return {'items': call(events.catalog)}

    @app.delete('/api/plugins/events/{event_id}', dependencies=admin)
    def remove_event(event_id: str, digest: str):
        return call(events.remove, event_id, digest)

    @app.post('/api/plugins/events/{event_id}/test-frame', dependencies=admin)
    def test_event(event_id: str, device_id: str):
        return call(studio.test_event, service, events, event_id, device_id)

    def run_directory(request, run_id, device_id):
        if device_id or not _request_is_loopback(request):
            if not device_id or not service._owns_run(device_id, run_id):
                raise HTTPException(404, '找不到该运行')
        directory = resolve_run_directory(service.workspace_dir, run_id)
        if directory is None:
            raise HTTPException(404, '找不到该运行')
        return directory

    def frames(request, run_id, device_id):
        directory = run_directory(request, run_id, device_id)
        try:
            return read_frames(directory)
        except (ValueError, OSError) as exc:
            raise HTTPException(404, '没有可用的回放截图') from exc

    @app.get('/api/runs/{run_id}/replay-frames')
    def replay_frames(request: Request, run_id: str, device_id: str = ''):
        return {'frames': frame_metadata(frames(request, run_id, device_id))}

    @app.get('/api/runs/{run_id}/replay-frame/{index}')
    def replay_frame(request: Request, run_id: str, index: int, device_id: str = ''):
        directory = run_directory(request, run_id, device_id)
        try:
            pixels = frame_webp(read_directory_frame(directory, index))
        except IndexError as exc:
            raise HTTPException(404, '截图序号不存在') from exc
        except (ValueError, OSError) as exc:
            raise HTTPException(404, '没有可用的回放截图') from exc
        return Response(pixels, media_type='image/webp',
                        headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})

    @app.get('/api/runs/{run_id}/profile')
    def run_profile(request: Request, run_id: str, device_id: str = ''):
        directory = run_directory(request, run_id, device_id)
        path = directory / 'profile.json'
        try:
            if not path.is_file() or path.is_symlink():
                raise ValueError('运行未记录性能剖析')
            path = within_project(path, directory)
        except (ValueError, OSError) as exc:
            raise HTTPException(404, '运行未记录性能剖析') from exc
        payload = read_json(path, {})
        if not isinstance(payload, dict):
            raise HTTPException(422, '无法解析性能剖析')
        allowed = ('columns', 'cache_hit_rate', 'prefilter_reject_rate', 'recognitions', 'cache_hits',
                   'prefilter_rejects', 'latency', 'sample_window', 'omitted_groups')
        return {key: payload[key] for key in allowed if key in payload}
