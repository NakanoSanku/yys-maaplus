"""Local-administrator routes for the UI workbench."""
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from .workbench import Workbench, RevisionConflict


def router(service, require_admin):
    routes = APIRouter(prefix='/api/developer', dependencies=[Depends(require_admin)])
    workbench = Workbench(service.workspace_dir)

    def call(fn, *args):
        try:
            return fn(*args)
        except RevisionConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            raise HTTPException(400, str(exc)) from exc

    @routes.get('/screens')
    def screens():
        return call(workbench.catalog)

    @routes.get('/screens/{screen_id}')
    def page(screen_id: str):
        return call(workbench.page, screen_id)

    @routes.post('/screens/{screen_id}/save')
    def save(screen_id: str, payload: dict = Body(...)):
        return call(workbench.save, screen_id, payload.get('revision'), payload.get('changes', {}))

    @routes.post('/screens/{screen_id}/test')
    def test(screen_id: str, payload: dict = Body(...)):
        return call(workbench.test, screen_id, payload.get('image_id', ''),
                    payload.get('changes', {}), payload.get('keys'))

    @routes.post('/screens/{screen_id}/fixture')
    def fixture(screen_id: str, payload: dict = Body(...)):
        return call(workbench.fixture_image, screen_id, payload.get('fixture_id'))

    @routes.post('/screens/{screen_id}/crop')
    def crop(screen_id: str, payload: dict = Body(...)):
        return call(workbench.crop_template, screen_id, payload.get('image_id', ''), payload.get('region'))

    @routes.get('/templates')
    def template(path: str = Query(...)):
        return FileResponse(call(workbench.template_file, path), headers={'Cache-Control': 'no-store'})

    @routes.get('/templates/catalog')
    def template_catalog():
        return call(workbench.template_catalog)

    @routes.post('/screens/{screen_id}/templates')
    def upload_template(screen_id: str, payload: dict = Body(...)):
        return call(workbench.upload_template, screen_id, payload.get('data'))

    @routes.post('/images')
    def upload(payload: dict = Body(...)):
        return call(workbench.upload, payload.get('data'))

    @routes.get('/images/{image_id}')
    def image(image_id: str):
        return FileResponse(call(workbench.image_file, image_id), media_type='image/png')

    @routes.post('/devices/{device_id}/capture')
    def capture(device_id: str):
        result = call(service.capture_screenshot, device_id)
        if not result.get('captured'):
            raise HTTPException(409, result.get('reason') or '设备暂时无法截图')
        png, captured_at = call(service.get_screenshot_png, device_id)
        return {**call(workbench.store_image, png), 'captured_at': captured_at}

    return routes
