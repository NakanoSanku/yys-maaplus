"""Local administration and the bounded peer-only squad exchange endpoint."""

import asyncio
import json

from fastapi import Body, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from .cluster import MAX_BODY, PEER_PATH


async def _read_peer_json(request):
    body = bytearray()
    async for chunk in request.stream():
        if len(chunk) > MAX_BODY - len(body):
            raise HTTPException(413, '协作请求内容超出大小限制')
        body.extend(chunk)
    try:
        return json.loads(body)
    except (ValueError, RecursionError) as error:
        raise HTTPException(400, '协作请求不是有效 JSON') from error


def register_cluster_routes(app, service, call, require_admin):
    admin = [Depends(require_admin)]

    @app.get('/api/cluster', dependencies=admin)
    def cluster_status():
        return service.cluster.status()

    @app.put('/api/cluster', dependencies=admin)
    def configure_cluster(payload: dict = Body(...)):
        return call(service.cluster.configure, payload)

    @app.post('/api/cluster/squads', dependencies=admin)
    def launch_cluster_squad(payload: dict = Body(...)):
        return call(service.cluster.launch, payload)

    @app.get('/api/cluster/fleet', dependencies=admin)
    def cluster_fleet():
        return call(service.cluster.fleet)

    @app.post(PEER_PATH)
    async def cluster_exchange(request: Request):
        try:
            payload = await asyncio.wait_for(_read_peer_json(request), timeout=2)
            result = await asyncio.to_thread(service.cluster.exchange, request.state.cluster_peer, payload)
        except asyncio.TimeoutError as error:
            raise HTTPException(408, '协作请求传输超时') from error
        except KeyError as error:
            raise HTTPException(404, '协作会话不存在') from error
        except PermissionError as error:
            raise HTTPException(401, '可信同伴授权已失效', headers={'WWW-Authenticate': 'Bearer'}) from error
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return JSONResponse(result, headers={'Cache-Control': 'no-store'})
