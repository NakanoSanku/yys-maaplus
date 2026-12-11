"""Backup, cloud sync and notification endpoints."""
from __future__ import annotations

from .backup import LABELS as BACKUP_LABELS, MAX_JSON_UPLOAD_BYTES, MAX_UPLOAD_BYTES
from base64 import b64decode
from binascii import Error as Base64Error
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from typing import Any, Literal
import asyncio
import json
import logging


def register_backup_routes(app, resolved_service, _call, require_admin):
    router = APIRouter()

    @router.get('/api/notifications', dependencies=[Depends(require_admin)])
    def get_notifications(response: Response) -> dict[str, Any]:
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.notifications.view)

    @router.put('/api/notifications', dependencies=[Depends(require_admin)])
    def save_notifications(response: Response, payload: Any = Body(default=None)) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail='消息推送设置必须是 JSON 对象')
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.notifications.save, payload)

    @router.post('/api/notifications/test', dependencies=[Depends(require_admin)])
    def test_notification(payload: Any = Body(default=None)) -> dict[str, Any]:
        if payload is None:
            payload = {}
        if not isinstance(payload, dict) or payload.keys() - {'channel', 'image'}:
            raise HTTPException(status_code=400, detail='测试渠道或图片选项无效')
        return _call(resolved_service.notifications.test, **payload)

    @router.get('/api/backup/export', dependencies=[Depends(require_admin)])
    def export_backup(include_secrets: Literal['true', 'false'] = 'false') -> Response:
        if include_secrets == 'true':
            raise HTTPException(status_code=400, detail='含密钥备份需要使用加密导出')
        return backup_response(*_call(resolved_service.export_backup))

    def backup_response(content, filename):
        content_type = 'application/octet-stream' if filename.endswith('.yysbak') else 'application/zip'
        return Response(content, media_type=content_type, headers={
            'Content-Disposition': f'attachment; filename="{filename}"', 'Cache-Control': 'no-store',
        })

    @router.post('/api/backup/export', dependencies=[Depends(require_admin)])
    def export_encrypted_backup(payload: Any = Body()) -> Response:
        if (not isinstance(payload, dict) or payload.keys() - {'include_secrets', 'password'}
                or type(payload.get('include_secrets', False)) is not bool or not isinstance(payload.get('password'), str)
                or not payload['password']):
            raise HTTPException(status_code=400, detail='请提交备份口令及密钥选项')
        return backup_response(*_call(resolved_service.export_backup, **payload))

    @router.post('/api/backup/import', dependencies=[Depends(require_admin)])
    async def import_backup(
        request: Request, response: Response, dry_run: bool = False,
        mode: Literal['merge', 'replace'] = 'merge', categories: list[str] | None = Query(None),
        confirm_webhook: bool = False,
    ) -> dict[str, Any]:
        content_type = request.headers.get('content-type', '').split(';', 1)[0].strip().lower()
        if content_type not in ('application/zip', 'application/json'):
            raise HTTPException(status_code=415, detail='请上传 ZIP 备份文件')
        limit = MAX_UPLOAD_BYTES if content_type == 'application/zip' else MAX_JSON_UPLOAD_BYTES
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > limit:
                raise HTTPException(status_code=413, detail='备份 ZIP 超出上传大小限制')
            content.extend(chunk)
        archive = bytes(content)
        password = ''
        if categories == ['']:
            categories = []
        if content_type == 'application/json':
            try:
                payload = json.loads(content)
                if not isinstance(payload, dict) or payload.keys() - {'archive', 'mode', 'categories', 'confirm_webhook', 'password'}:
                    raise ValueError
                archive = b64decode(payload['archive'], validate=True)
            except (ValueError, TypeError, KeyError, Base64Error, RecursionError):
                raise HTTPException(status_code=400, detail='导入请求需要有效的 Base64 ZIP 备份') from None
            mode = payload.get('mode', mode)
            categories = payload.get('categories', categories)
            confirm_webhook = payload.get('confirm_webhook', confirm_webhook)
            password = payload.get('password', '')
        response.headers['Cache-Control'] = 'no-store'
        result = await asyncio.to_thread(_call, resolved_service.import_backup, archive,
                                         dry_run=dry_run, mode=mode, categories=categories,
                                         confirm_webhook=confirm_webhook, password=password)
        request.state.skip_audit = dry_run
        if not dry_run:
            counts = '，'.join(f'{BACKUP_LABELS[key]}新增 {value["added"]}、覆盖 {value["overwritten"]}、'
                              f'跳过 {value["skipped"]}、移除 {value["removed"]}'
                              for key, value in result['categories'].items() if value['selected'])
            logging.getLogger('uvicorn.error').info('控制台配置导入完成（%s）%s', mode, counts)
        return result

    @router.get('/api/backup/cloud', dependencies=[Depends(require_admin)])
    def cloud_backup_settings(response: Response):
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.cloud_sync.view)

    @router.put('/api/backup/cloud', dependencies=[Depends(require_admin)])
    def save_cloud_backup_settings(response: Response, payload: Any = Body()):
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.cloud_sync.configure, payload)

    @router.post('/api/backup/cloud/push', dependencies=[Depends(require_admin)])
    def push_cloud_backup(response: Response):
        response.headers['Cache-Control'] = 'no-store'
        return _call(resolved_service.cloud_sync.push)

    @router.post('/api/backup/cloud/restore', dependencies=[Depends(require_admin)])
    def restore_cloud_backup(request: Request, response: Response, payload: Any = Body()):
        if not isinstance(payload, dict) or payload.keys() - {
                'dry_run', 'revision', 'mode', 'categories', 'confirm_webhook'}:
            raise HTTPException(status_code=400, detail='云端恢复选项无效')
        response.headers['Cache-Control'] = 'no-store'
        result = _call(resolved_service.cloud_sync.restore, **payload)
        request.state.skip_audit = payload.get('dry_run', True) is True
        return result

    app.include_router(router)
