"""Local stdio MCP with a separate, explicitly enabled control surface."""

from contextlib import redirect_stdout
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from io import StringIO
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .assets import PACKAGED, SOURCE_ROOT, example_config
from .paths import within_project


MODERN = '2026-07-28'
LEGACY = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
_META_VERSION = 'io.modelcontextprotocol/protocolVersion'
_MAX_REQUEST = 64 * 1024
_MAX_RESPONSE = 12 * 1024**2
_DEVICE = {'type': 'string', 'pattern': '^[A-Za-z0-9_-]{1,96}$'}
_TEXT = {'type': 'string', 'minLength': 1, 'maxLength': 96}
_RUN = {'device_id': _DEVICE, 'run_id': _DEVICE}
_ACCOUNT = {'device_id': _DEVICE, 'account_id': _DEVICE}
TOOLS = {
    'get_fleet_status': ('读取设备状态及队列进度', {}, (), False),
    'capture_device_frame': ('读取设备截图，可按需刷新', {
        'device_id': _DEVICE, 'fresh': {'type': 'boolean', 'default': True},
    }, ('device_id',), False),
    'list_run_history': ('读取执行历史', {
        'device_id': _DEVICE, 'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
    }, (), False),
    'get_run_profile': ('读取识别性能剖析', _RUN, tuple(_RUN), False),
    'get_anomalies': ('读取异常分布和点击统计', {
        'device_id': _DEVICE, 'days': {'type': 'integer', 'minimum': 1, 'maximum': 90},
    }, (), False),
    'get_daily_digest': ('读取设备或账号的每日报告', _ACCOUNT, ('device_id',), False),
    'list_pending_journals': ('读取待核对的资源账本', _ACCOUNT, ('device_id',), False),
    'run_doctor': ('执行离线安装和配置体检', {}, (), False),
    'read_requirements_status': ('读取需求清单的勾选状态', {}, (), False),
    'enqueue_task': ('将通过操作员门禁的任务加入队列', {
        **_ACCOUNT, 'task': _TEXT, 'times': {'type': 'integer', 'minimum': 1, 'maximum': 500},
    }, ('device_id', 'task'), True),
    'pause_device': ('暂停已配置的设备', {'device_id': _DEVICE}, ('device_id',), True),
    'resume_device': ('继续已配置设备的运行', {'device_id': _DEVICE}, ('device_id',), True),
    'export_replay_bundle': ('将回放 HTML 导出到工作区', _RUN, tuple(_RUN), True),
    'trigger_smoke': ('执行离线冒烟，或探测配置白名单内的设备', {'device_id': _DEVICE}, (), True),
}
RESOURCES = {
    'yys://fleet': ('设备状态', 'get_fleet_status'),
    'yys://requirements': ('需求状态', 'read_requirements_status'),
}


def workspace_id(workspace):
    return sha256(os.fsencode(os.path.normcase(Path(workspace).resolve()))).hexdigest()


def validate_arguments(name, arguments, *, allow_control):
    if not isinstance(name, str) or name not in TOOLS or (TOOLS[name][3] and allow_control is not True):
        raise ValueError('工具不可用')
    _, fields, required, _ = TOOLS[name]
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict) or arguments.keys() - fields.keys() or set(required) - arguments.keys():
        raise ValueError('工具参数无效')
    for key, value in arguments.items():
        field = fields[key]
        if field['type'] == 'integer':
            valid = type(value) is int and field['minimum'] <= value <= field['maximum']
        elif field['type'] == 'boolean':
            valid = type(value) is bool
        elif 'pattern' in field:
            valid = isinstance(value, str) and re.fullmatch(field['pattern'], value)
        else:
            valid = isinstance(value, str) and field['minLength'] <= len(value) <= field['maxLength']
        if not valid:
            raise ValueError(f'工具参数 {key} 无效')
    return arguments


def configuration_for(workspace):
    primary = Path(workspace) / 'config.toml'
    return within_project(primary, workspace) if primary.is_file() else example_config()


def requirements_status(workspace):
    candidates = (within_project(Path(workspace) / 'docs/REQUIREMENTS.md', workspace),
                  PACKAGED / 'REQUIREMENTS.md', SOURCE_ROOT / 'docs/REQUIREMENTS.md')
    path = next((choice for choice in candidates if choice.is_file()), None)
    if path is None or path.stat().st_size > 1024**2:
        raise ValueError('需求文档不可用')
    rows = {key: mark == 'x' for mark, key in re.findall(
        r'^- \[([ x])\] \x60(REQ-[A-Z]+\d+)\x60', path.read_text('utf-8-sig'), re.MULTILINE,
    )}
    return {'total': len(rows), 'accepted': sum(rows.values()),
            'requirements': [{'id': key, 'accepted': checked} for key, checked in rows.items()]}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class ConsoleBridge:
    def __init__(self, workspace, port, *, allow_control):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('控制台端口无效')
        self.workspace = Path(workspace).resolve()
        self.url = f'http://127.0.0.1:{port}/api/mcp/tool'
        self.allow_control = allow_control
        self.opener = build_opener(ProxyHandler({}), _NoRedirect())

    def call(self, name, arguments):
        if name == 'read_requirements_status':
            return requirements_status(self.workspace)
        if name == 'run_doctor':
            from .doctor import doctor

            output = StringIO()
            with redirect_stdout(output):
                rc = doctor(config=configuration_for(self.workspace), workspace=self.workspace)
            return {'passed': rc == 0, 'report': output.getvalue()[:64 * 1024]}
        request = Request(self.url, data=json.dumps({
            'workspace': workspace_id(self.workspace), 'name': name, 'arguments': arguments,
            'allow_control': self.allow_control,
        }).encode(), method='POST', headers={'Content-Type': 'application/json'})
        try:
            with self.opener.open(request, timeout=30 if name == 'trigger_smoke' else 8) as response:
                data = response.read(_MAX_RESPONSE + 1)
        except HTTPError as error:
            try:
                detail = json.loads(error.read(4096)).get('detail')
            except (ValueError, AttributeError):
                detail = None
            finally:
                error.close()
            raise ValueError(detail[:300] if isinstance(detail, str) else f'控制台返回 HTTP {error.code}') from None
        except (URLError, OSError):
            raise ValueError('请先启动对应工作区的本机控制台') from None
        if len(data) > _MAX_RESPONSE:
            raise ValueError('控制台响应超出大小限制')
        return json.loads(data)


class _ProtocolError(ValueError):
    def __init__(self, code, message, data=None):
        self.error = {'code': code, 'message': message}
        if data is not None:
            self.error['data'] = data


class ProtocolServer:
    def __init__(self, call, *, allow_control=False):
        self.call = call
        self.allow_control = allow_control
        self.initialized = False
        self.negotiated = None
        try:
            current = version('yys-maaplus')
        except PackageNotFoundError:
            current = 'development'
        self.info = {'name': 'yys-maaplus', 'version': current}
        self.capabilities = {'tools': {'listChanged': False}, 'resources': {'listChanged': False}}

    def handle(self, frame):
        reply = {'jsonrpc': '2.0', 'id': None}
        try:
            try:
                request = json.loads(frame)
            except (ValueError, UnicodeError, RecursionError):
                raise _ProtocolError(-32700, 'JSON 解析失败') from None
            if (not isinstance(request, dict) or request.get('jsonrpc') != '2.0'
                    or not isinstance(request.get('method'), str)):
                raise _ProtocolError(-32600, 'JSON-RPC 请求无效')
            method = request['method']
            if 'id' not in request:
                if method == 'notifications/initialized' and self.negotiated:
                    self.initialized = True
                return None  # Notifications never invoke tools.
            reply['id'] = request['id']
            if type(reply['id']) not in (int, str):
                reply['id'] = None
                raise _ProtocolError(-32600, '请求 ID 无效')
            params = request.get('params', {})
            if params is None:
                params = {}
            if not isinstance(params, dict) or not isinstance(params.get('_meta', {}), dict):
                raise _ProtocolError(-32602, '请求参数无效')
            requested = params.get('_meta', {}).get(_META_VERSION)
            modern = requested is not None or method == 'server/discover'
            if modern and requested not in (None, MODERN):
                raise _ProtocolError(-32022, 'Unsupported protocol version',
                                     {'supported': [MODERN, *LEGACY], 'requested': requested})
            result = self._result(method, params, modern)
            reply['result'] = {'resultType': 'complete', **result} if modern else result
        except _ProtocolError as error:
            reply['error'] = error.error
        return reply

    def _result(self, method, params, modern):
        if method == 'initialize' and not modern:
            desired = params.get('protocolVersion')
            self.negotiated = desired if desired in LEGACY else LEGACY[0]
            self.initialized = False
            return {'protocolVersion': self.negotiated, 'serverInfo': self.info, 'capabilities': self.capabilities}
        if method == 'server/discover':
            return {'supportedVersions': [MODERN], 'capabilities': self.capabilities,
                    '_meta': {'io.modelcontextprotocol/serverInfo': self.info}}
        if not modern and not self.initialized and method != 'ping':
            raise _ProtocolError(-32600, '请先完成 MCP 初始化')
        if method == 'ping':
            return {}
        if method == 'tools/list':
            return {'tools': [
                {'name': key, 'description': description,
                 'inputSchema': {'type': 'object', 'properties': fields, 'required': list(required),
                                 'additionalProperties': False},
                 'annotations': {'readOnlyHint': not control}}
                for key, (description, fields, required, control) in sorted(TOOLS.items())
                if self.allow_control or not control
            ]}
        if method == 'tools/call':
            return self._tool(params.get('name'), params.get('arguments', {}))
        if method == 'resources/list':
            return {'resources': [{'uri': uri, 'name': name, 'mimeType': 'application/json'}
                                  for uri, (name, _) in RESOURCES.items()]}
        if method == 'resources/read':
            uri = params.get('uri')
            if not isinstance(uri, str) or uri not in RESOURCES:
                raise _ProtocolError(-32602, '资源不存在')
            try:
                value = self.call(RESOURCES[uri][1], {})
            except (ValueError, OSError, RuntimeError) as error:
                raise _ProtocolError(-32602, str(error)[:300]) from None
            return {'contents': [{'uri': uri, 'mimeType': 'application/json',
                                  'text': json.dumps(value, ensure_ascii=False)}]}
        raise _ProtocolError(-32601, '方法不存在')

    def _tool(self, name, arguments):
        try:
            arguments = validate_arguments(name, arguments, allow_control=self.allow_control)
        except ValueError as error:
            raise _ProtocolError(-32602, str(error)) from None
        try:
            value = self.call(name, arguments)
            extra = []
            if name == 'capture_device_frame' and 'image' in value:
                value = dict(value)
                extra.append({'type': 'image', 'data': value.pop('image'), 'mimeType': value['mime_type']})
            text = json.dumps(value, ensure_ascii=False, allow_nan=False)
        except (OSError, ValueError, RuntimeError) as error:
            return {'isError': True, 'content': [{'type': 'text', 'text': str(error)[:500]}]}
        return {'isError': False, 'structuredContent': value, 'content': [{'type': 'text', 'text': text}, *extra]}


def serve(workspace, port, *, allow_control):
    bridge = ConsoleBridge(workspace, port, allow_control=allow_control)
    protocol = ProtocolServer(bridge.call, allow_control=allow_control)
    stream = sys.stdin.buffer
    while frame := stream.readline(_MAX_REQUEST + 1):
        if len(frame) > _MAX_REQUEST:
            while frame and not frame.endswith(b'\n'):
                frame = stream.readline(_MAX_REQUEST + 1)
            response = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': '请求过大'}}
        else:
            response = protocol.handle(frame)
        if response is not None:
            print(json.dumps(response, ensure_ascii=True, allow_nan=False), flush=True)
    return 0
