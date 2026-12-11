"""Authenticated WebSocket events and log subscriptions."""
from __future__ import annotations

from .auth import SESSION_COOKIE_NAME, is_allowed_origin
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from typing import Any
import asyncio
import json


def register_ws_routes(app, resolved_service, _request_is_loopback, resolved_auth,
                       resolved_lan, active_remote_websockets):
    router = APIRouter()

    @router.websocket('/api/ws')
    async def websocket_endpoint(
        websocket: WebSocket, device_id: str | None = Query(default=None), log_backlog: bool = Query(True),
        compact_progress: bool = Query(False),
    ) -> None:
        origin = websocket.headers.get('origin')
        if not is_allowed_origin(origin, host_header=websocket.headers.get('host'), lan=resolved_lan,
                                 scheme=websocket.url.scheme):
            await websocket.close(code=1008)
            return
        is_remote = not _request_is_loopback(websocket)
        if is_remote:
            session_id = websocket.cookies.get(SESSION_COOKIE_NAME)
            if not resolved_auth.validate_session(session_id):
                await websocket.close(code=1008)
                return
        await websocket.accept()
        if is_remote:
            active_remote_websockets.add(websocket)
        client_id, queue = resolved_service.broadcaster.subscribe(device_id=device_id, compact_progress=compact_progress)
        try:
            async def send_snapshot() -> None:
                # The snapshot waits on the service lock; keep the event loop free meanwhile.
                snapshot = await asyncio.to_thread(resolved_service.snapshot)
                await websocket.send_json({'type': 'snapshot', **snapshot})
                if not log_backlog:
                    return
                ids = [device_id] if device_id else [dev['id'] for dev in snapshot['devices']]
                for dev_id in ids:
                    backlog = resolved_service.log_store.query(dev_id, limit=20000)
                    await websocket.send_json({'type': 'log_backlog', 'device_id': dev_id,
                                               'entries': backlog, 'replace': True})

            await send_snapshot()

            log_subscription: tuple[str, str, frozenset[str]] | None = None

            async def _reader() -> None:
                nonlocal log_subscription
                try:
                    while True:
                        msg = await websocket.receive_text()
                        if msg == 'ping':
                            if is_remote and not resolved_auth.validate_session(session_id):
                                await websocket.close(code=1008)
                                return
                            resolved_service.broadcaster.push(queue, {'type': 'pong'})
                        elif msg.startswith('{') and len(msg) <= 1024:
                            try:
                                command = json.loads(msg)
                            except ValueError:
                                continue
                            if (isinstance(command, dict) and command.get('type') == 'subscribe_logs'
                                    and isinstance(command.get('device_id'), str) and command.get('mode') in ('step', 'all')):
                                level = command.get('level') or ''
                                if not isinstance(level, str):
                                    continue
                                allowed = {'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'}
                                levels = frozenset(level.split(',')) if level else frozenset()
                                if levels <= allowed:
                                    log_subscription = (command['device_id'], command['mode'], levels)
                                    resolved_service.broadcaster.subscribe_logs(client_id, log_subscription)
                except (WebSocketDisconnect, RuntimeError):
                    pass

            reader_task = asyncio.create_task(_reader())
            wait_next: asyncio.Task[Any] | None = None
            try:
                while True:
                    if wait_next is None:
                        wait_next = asyncio.create_task(queue.get())
                    done, _pending = await asyncio.wait(
                        {reader_task, wait_next},
                        timeout=30,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if is_remote and not resolved_auth.validate_session(session_id, touch=False):
                        await websocket.close(code=1008)
                        break
                    if not done:
                        continue
                    if reader_task in done:
                        break
                    event = wait_next.result()
                    wait_next = None
                    if event['type'] == 'resync_required':
                        await send_snapshot()
                    else:
                        if resolved_service.broadcaster.accepts_log(log_subscription, event):
                            await websocket.send_json(event)
            finally:
                reader_task.cancel()
                if wait_next is not None and not wait_next.done():
                    wait_next.cancel()
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            active_remote_websockets.discard(websocket)
            resolved_service.broadcaster.unsubscribe(client_id)

    app.include_router(router)
