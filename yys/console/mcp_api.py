"""Workspace-bound bridge for the stdio MCP process, available only on loopback."""

from base64 import b64encode
from contextlib import suppress
from dataclasses import replace
from hashlib import sha256
import sqlite3
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, HTTPException

from ..atomic_io import atomic_write_text
from ..mcp_server import TOOLS, configuration_for, validate_arguments, workspace_id
from ..paths import within_project
from ..tasks import find_task
from .config_store import prepare_task_settings, validate_toml_text
from .history import resolve_run_directory
from .models import read_json
from .paths import config_path as resolve_config_path
from .paths import validate_adb_path
from .safety import OperatorOptionsDenied, require_config_approval


def _run_directory(service, args):
    if not service._owns_run(args['device_id'], args['run_id']):
        raise KeyError('run')
    directory = resolve_run_directory(service.workspace_dir, args['run_id'])
    if directory is None:
        raise KeyError('run')
    return directory


def fleet_status(service):
    rows = []
    for device in service.list_devices():
        worker = device['worker']
        item = worker.get('current_item') or {}
        rows.append({
            'id': device['id'], 'name': device['name'], 'state': worker.get('state', 'idle'),
            'pending_count': device['pending_count'], 'manual_hold': bool(device.get('manual_hold')),
            'current': {key: item[key] for key in ('task', 'task_name', 'completed', 'times') if key in item},
        })
    return {'devices': rows}


def _capture(service, device_id, *, fresh=True):
    data, captured_at, age = service.remote_frames.get(device_id, fresh=fresh)
    if not data or len(data) > 6 * 1024**2 or not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('未取得可用的设备截图')
    return {'captured_at': captured_at, 'age_seconds': age, 'bytes': len(data), 'device_id': device_id,
            'image': b64encode(data).decode('ascii'), 'mime_type': 'image/png'}


def _run_profile(service, args):
    directory = _run_directory(service, args)
    path = within_project(directory / 'profile.json', directory)
    if not path.is_file() or path.stat().st_size > 2 * 1024**2:
        raise KeyError('profile')
    profile = read_json(path, {})
    if not isinstance(profile, dict):
        raise ValueError('运行剖析记录无效')
    allowed = ('columns', 'cache_hit_rate', 'prefilter_reject_rate', 'recognitions', 'cache_hits',
               'prefilter_rejects', 'latency', 'sample_window', 'omitted_groups')
    return {key: profile[key] for key in allowed if key in profile}


def _export_replay(service, args):
    from ..replay_bundle import html_for, read_frames

    html = html_for(read_frames(_run_directory(service, args)))
    workspace = service.workspace_dir
    output = within_project(workspace / '.maaplus/feedback' / f'mcp-replay-{uuid4().hex}.html', workspace)
    atomic_write_text(output, html)
    payload = html.encode('utf-8')
    return {'path': str(output), 'bytes': len(payload), 'sha256': sha256(payload).hexdigest()}


def _smoke(service, device_id):
    from ..settings import load
    from ..smoke import run

    workspace = service.workspace_dir
    output = within_project(workspace / '.maaplus/smoke' / f'mcp-{uuid4().hex}' / 'report.json', workspace)
    if not device_id:
        return run(load(configuration_for(workspace)), offline=True, output=output)
    device = service._ensure_device(device_id)
    settings = load(service._config_path_for(device_id=device_id))
    adb_path = validate_adb_path(device.adb_path, workspace)
    settings = replace(settings, device=replace(settings.device, adb_path=adb_path))
    return run(settings, serial=device.serial, output=output)


def _enqueue(service, args):
    with service._lifecycle_lock, service._config_lock:
        if service._closed:
            raise RuntimeError('控制台已关闭')
        device = service._ensure_device(args['device_id'])
        account = service._account_for(device.id, args.get('account_id', ''))
        profile = device.accounts.get(account)
        path = (resolve_config_path(profile.config_file, service.workspace_dir) if profile
                else service._config_path_for(device_id=device.id))
        spec = find_task(args['task'])
        if spec is None:
            raise ValueError('未知任务')
        raw = path.read_text(encoding='utf-8-sig')
        configured = validate_toml_text(raw, path)
        if profile:
            explicit_keys = configured.explicit_keys
            configured = replace(configured, account_switch=replace(configured.account_switch,
                login_id=profile.login_id, channel=profile.channel, role=profile.role, server=profile.server))
            object.__setattr__(configured, 'explicit_keys', explicit_keys)
        effective, _ = prepare_task_settings(configured, spec, args.get('times'), device_serial=device.serial,
                                            safe_mode=device.safe_mode)
        try:
            require_config_approval(path, raw, effective, spec.key)
            if profile and spec.key != 'account_switch':
                require_config_approval(path, raw, effective, 'account_switch')
        except ValueError as error:
            raise OperatorOptionsDenied(str(error)) from error
        item = service.enqueue(**{**args, 'account_id': account}, operator=True)
    return {key: item[key] for key in ('id', 'task', 'task_name', 'times', 'account_id', 'status') if key in item}


def execute(service, name, args):
    match name:
        case 'get_fleet_status':
            return fleet_status(service)
        case 'capture_device_frame':
            return _capture(service, args['device_id'], fresh=args.get('fresh', True))
        case 'list_run_history':
            rows = service.list_history(limit=args.get('limit', 30), device_id=args.get('device_id', ''))
            keys = ('run_id', 'device_id', 'task', 'task_name', 'status', 'outcome', 'completed', 'started_at', 'finished_at')
            return {'items': [{key: row[key] for key in keys if key in row} for row in rows]}
        case 'get_run_profile':
            return _run_profile(service, args)
        case 'get_anomalies':
            return service.list_anomalies(days=args.get('days', 7), device_id=args.get('device_id', ''))
        case 'get_daily_digest':
            return service.resource_digest(**args)
        case 'list_pending_journals':
            return {'items': service.list_pending_journals(**args)}
        case 'enqueue_task':
            return _enqueue(service, args)
        case 'pause_device':
            return service.pause_device(**args)
        case 'resume_device':
            return service.resume_device(**args)
        case 'export_replay_bundle':
            return _export_replay(service, args)
        case 'trigger_smoke':
            return _smoke(service, args.get('device_id'))
        case _:
            raise ValueError('该工具仅在 stdio 进程内提供')


def register_mcp_routes(app, service):
    from .api import require_admin

    router = APIRouter(dependencies=[Depends(require_admin)])
    identity = workspace_id(service.workspace_dir)

    @router.post('/api/mcp/tool')
    def local_tool(payload: dict = Body(...)):
        if payload.get('workspace') != identity:
            raise HTTPException(409, '控制台运行在另一工作区')
        if payload.keys() - {'workspace', 'name', 'arguments', 'allow_control'}:
            raise HTTPException(400, '工具请求格式无效')
        name = payload.get('name')
        try:
            args = validate_arguments(name, payload.get('arguments', {}), allow_control=payload.get('allow_control'))
            result = execute(service, name, args)
        except OperatorOptionsDenied as error:
            raise HTTPException(403, str(error)) from error
        except KeyError as error:
            raise HTTPException(404, '未找到对应设备或运行') from error
        except sqlite3.Error as error:
            raise HTTPException(503, '控制台数据库暂时不可用') from error
        except (OSError, ValueError, RuntimeError) as error:
            raise HTTPException(400, str(error)) from error
        if TOOLS[name][3]:
            with suppress(OSError, ValueError, sqlite3.Error):
                service.audit.record('mcp', name.replace('_', '-'), target=args.get('device_id', ''))
        return result

    app.include_router(router)
