"""Windows notification area host for the local console."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from base64 import b64encode
from pathlib import Path
import ctypes
from ctypes import wintypes
import logging
import os
import subprocess
import sys
from threading import Event, Lock, Thread
from time import monotonic, sleep
from urllib.request import ProxyHandler, build_opener
import webbrowser


_REGISTRY_NAME = 'YYS MaaPlus'
_APP_ID = 'YYS.MaaPlus'
_CONTINUOUS = 0x80000000
_PREVENT_SLEEP = 0x1
_LOG = logging.getLogger(__name__)


def default_workspace():
    local = os.environ.get('LOCALAPPDATA')
    return Path(local) / 'YYS-MaaPlus' if local else Path.cwd()


@contextmanager
def tray_instance(port):
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    api.CreateMutexW.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = (wintypes.HANDLE,)
    ctypes.set_last_error(0)
    handle = api.CreateMutexW(None, False, f'Local\\YYS.MaaPlus.Tray.{port}')
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    acquired = ctypes.get_last_error() != 183
    try:
        yield acquired
    finally:
        api.CloseHandle(handle)


def _console_is_running(base):
    import json

    try:
        with build_opener(ProxyHandler({})).open(base + '/api/auth/status', timeout=.5) as response:
            return json.loads(response.read(4096)).get('can_admin') is True
    except (OSError, ValueError, AttributeError):
        return False


def set_autostart(workspace, port, enabled, *, lan=False):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run',
                            access=winreg.KEY_SET_VALUE) as key:
        if enabled:
            launcher = Path(sys.executable).with_name('pythonw.exe')
            if not launcher.is_file():
                raise RuntimeError('找不到当前 Python 的无窗口启动器')
            argv = [str(launcher), '-m', 'yys', 'tray', '--background', '--config-dir', str(workspace),
                    '--port', str(port)]
            if lan:
                argv.append('--lan')
            command = subprocess.list2cmdline(argv)
            winreg.SetValueEx(key, _REGISTRY_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, _REGISTRY_NAME)
            except FileNotFoundError:
                pass


def _notify_attention(icon, names):
    shell = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    message = '需要处理的模拟器：' + '、'.join(name[:48] for name in names[:4])
    if len(names) > 4:
        message += f'等 {len(names)} 台'
    command = r'''
$ErrorActionPreference = 'Stop'
$Manager = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime]
$xml = $Manager::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$text = $xml.GetElementsByTagName('text')
$text.Item(0).InnerText = 'MaaPlus 任务提醒'
$text.Item(1).InnerText = $env:YYS_TRAY_NOTICE
$toast = [Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType=WindowsRuntime]::new($xml)
$Manager::CreateToastNotifier('YYS.MaaPlus').Show($toast)
'''
    try:
        subprocess.run([str(shell), '-NoProfile', '-NonInteractive', '-EncodedCommand',
                        b64encode(command.encode('utf-16le')).decode('ascii')], timeout=5, check=True,
                       capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                       env={**os.environ, 'YYS_TRAY_NOTICE': message})
    except (OSError, subprocess.SubprocessError):
        icon.notify(message, 'MaaPlus 任务提醒')


def _worker_attention(devices):
    alerts = {}
    for device in devices:
        worker = device.get('worker') or {}
        if hold := device.get('manual_hold'):
            alerts[(device['id'], 'hold', hold.get('run_id'))] = device['name']
        elif worker.get('state') == 'error':
            alerts[(device['id'], 'error', worker.get('last_error'))] = device['name']
    return alerts


def _watch_workers(service, icon, stop):
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.SetThreadExecutionState.argtypes = (wintypes.DWORD,)
    api.SetThreadExecutionState.restype = wintypes.DWORD
    previous = set()
    busy = False
    try:
        while not stop.wait(1.0):
            devices = service.list_devices()
            active = any((device.get('worker') or {}).get('state') in ('starting', 'running', 'pausing', 'stopping')
                         for device in devices)
            if active != busy:
                api.SetThreadExecutionState(_CONTINUOUS | (_PREVENT_SLEEP if active else 0))
                busy = active
            alerts = _worker_attention(devices)
            if new := [name for key, name in alerts.items() if key not in previous]:
                _notify_attention(icon, new)
            previous = set(alerts)
    finally:
        api.SetThreadExecutionState(_CONTINUOUS)


def _icon():
    from PIL import Image, ImageDraw
    image = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((3, 3, 60, 60), radius=13, fill='#1e2332')
    draw.line([(14, 45), (14, 19), (31, 37), (48, 19), (48, 45)], width=5, fill='#ffffff')
    return image


class _MenuActions:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='yys-tray-menu')
        self.lock = Lock()
        self.pending = set()
        self.closed = False

    def submit(self, label, action, *args):
        with self.lock:
            if self.closed or label in self.pending:
                return
            self.pending.add(label)
            self.executor.submit(self._run, label, action, args)

    def _run(self, label, action, args):
        try:
            action(*args)
        except Exception:
            _LOG.exception('托盘操作失败：%s', label)
        finally:
            with self.lock:
                self.pending.remove(label)

    def close(self):
        with self.lock:
            self.closed = True
        self.executor.shutdown(wait=True, cancel_futures=True)


def run(*, port=8765, workspace=None, background=False, autostart=None, lan=False):
    if os.name != 'nt':
        raise ValueError('托盘模式需要 Windows')
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('控制台端口无效')
    from .console.server import _require_console_deps
    from .console.api import create_app
    from .console.auth import LanAuthManager, discover_private_ipv4_addresses, resolve_bind_host
    from .console.discovery import adb_idle_capture, adb_idle_input
    from .console.service import ConsoleService

    workspace = (workspace or default_workspace()).resolve()
    if autostart is not None:
        set_autostart(workspace, port, autostart, lan=lan)
    base = f'http://127.0.0.1:{port}'
    with tray_instance(port) as acquired:
        if not acquired:
            if background:
                return 0
            deadline = monotonic() + 4
            while not _console_is_running(base):
                if monotonic() >= deadline:
                    return 1
                sleep(.12)
            webbrowser.open(base)
            return 0
        if _console_is_running(base):
            if not background:
                webbrowser.open(base)
            return 0
        try:
            import pystray
        except ImportError:
            raise RuntimeError('托盘模式需要安装 desktop 可选依赖') from None
        shell32 = ctypes.WinDLL('shell32', use_last_error=True)
        shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = (wintypes.LPCWSTR,)
        shell32.SetCurrentProcessExplicitAppUserModelID(_APP_ID)
        workspace.mkdir(parents=True, exist_ok=True)
        service = ConsoleService(workspace, idle_capture_fn=adb_idle_capture, idle_input_fn=adb_idle_input)
        uvicorn = _require_console_deps()
        host = resolve_bind_host(None, lan=lan)
        ips = discover_private_ipv4_addresses(bind_host=host) if lan else None
        app = create_app(service, lan=lan, lan_ips=ips, bind_host=host, port=port, auth_manager=LanAuthManager(lan=lan))
        server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, access_log=False,
                                              proxy_headers=False, forwarded_allow_ips=''))
        stopping = Event()
        failed = Event()
        actions = _MenuActions()

        def open_console(_icon, _item):
            actions.submit('打开控制台', webbrowser.open, base)

        def show_windows(visible):
            from .window_manager import show_configured_windows
            show_configured_windows(service.list_devices(), visible=visible)

        menu = pystray.Menu(
            pystray.MenuItem('打开控制台', open_console, default=True),
            pystray.MenuItem('全部开始', lambda _icon, _item: actions.submit('全部开始', service.start_all)),
            pystray.MenuItem('全部暂停', lambda _icon, _item: actions.submit('全部暂停', service.pause_all)),
            pystray.MenuItem('全部停止', lambda _icon, _item: actions.submit('全部停止', service.stop_all)),
            pystray.MenuItem('隐藏模拟器', lambda _icon, _item: actions.submit('隐藏模拟器', show_windows, False)),
            pystray.MenuItem('显示模拟器', lambda _icon, _item: actions.submit('显示模拟器', show_windows, True)),
            pystray.MenuItem('退出', lambda icon, _item: icon.stop()),
        )
        icon = pystray.Icon('YYS-MaaPlus', _icon(), 'YYS MaaPlus', menu)

        def serve():
            try:
                server.run()
            except (OSError, SystemExit):
                failed.set()
            finally:
                if not stopping.is_set():
                    icon.stop()

        server_thread = Thread(target=serve, name='yys-tray-console', daemon=True)
        watch_thread = Thread(target=_watch_workers, args=(service, icon, stopping), daemon=True)

        def setup(current_icon):
            current_icon.visible = True
            server_thread.start()
            watch_thread.start()
            if not background:
                for _ in range(30):
                    if server.started:
                        webbrowser.open(base)
                        break
                    if failed.wait(.1):
                        break

        try:
            icon.run(setup=setup)
        finally:
            stopping.set()
            server.should_exit = True
            if server_thread.ident is not None:
                server_thread.join()
            if watch_thread.ident is not None:
                watch_thread.join()
            actions.close()
            service.close()
        return 1 if failed.is_set() else 0
