"""Local preview, installation and rollback for declarative packages."""

import asyncio

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response

from ..pack_format import MAX_ARCHIVE, PackStore, verify


async def _upload(request):
    if request.headers.get('content-type', '').partition(';')[0].strip() != 'application/octet-stream':
        raise HTTPException(415, '请上传 .yyspack 原始文件')
    result = bytearray()
    async for part in request.stream():
        if len(result) + len(part) > MAX_ARCHIVE:
            raise HTTPException(413, '资源包超过 16 MiB')
        result += part
    return bytes(result)


def register_pack_routes(app, service, call, require_admin):
    router = APIRouter(dependencies=[Depends(require_admin)])
    store = PackStore(service.workspace_dir)

    def read_catalog():
        items, unavailable = [], []
        keys = store.trusted()
        for record in store.records():
            pack = record.pack
            if pack:
                items.append({**pack.manifest, 'sha256': pack.digest, 'fingerprint': pack.fingerprint,
                              'trusted': pack.manifest['public_key'] in keys})
            else:
                unavailable.append({'id': record.identity, 'kind': record.kind, 'sha256': record.digest})
        return {'items': items, 'unavailable': unavailable}

    @router.get('/api/packs')
    def catalog():
        return call(read_catalog)

    @router.post('/api/packs/preview')
    async def preview(request: Request):
        data = await _upload(request)
        return await asyncio.to_thread(call, lambda: store.preview(verify(data)))

    @router.post('/api/packs/install')
    async def install(request: Request, expected: str, allow_untrusted: bool = False):
        if len(expected) != 64 or any(char not in '0123456789abcdef' for char in expected):
            raise HTTPException(400, '请先核对预览后安装')
        data = await _upload(request)
        return await asyncio.to_thread(call, store.install, data, expected=expected, allow_untrusted=allow_untrusted)

    @router.post('/api/packs/{pack_id}/rollback')
    def rollback(pack_id: str, payload: dict = Body(...)):
        expected = payload.get('expected', '')
        if not isinstance(expected, str) or not expected:
            raise HTTPException(400, '请先确认当前资源包版本')
        return call(store.rollback, pack_id, expected=expected)

    @router.get('/api/packs/{pack_id}/assets/{asset}')
    def download(pack_id: str, asset: str):
        pack = call(store.active, pack_id)
        if pack is None or asset not in pack.assets:
            raise HTTPException(404, '找不到已安装的资源文件')
        return Response(pack.assets[asset], media_type='application/octet-stream', headers={
            'Content-Disposition': f'attachment; filename="{asset}"', 'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff',
        })

    app.include_router(router)
