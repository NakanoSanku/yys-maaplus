"""Read installed emulator metadata and control named instances using vendor managers."""
from __future__ import annotations

import csv
import json
import logging
import os
import re
import subprocess
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .adb import AdbError, adb, run_command


def _positive_integer(*values):
    for value in values:
        if re.fullmatch(r'[0-9]{1,18}', str(value)) and int(value) > 0:
            return int(value)
    return 0


def _hex_window_handle(value):
    if isinstance(value, str) and re.fullmatch(r'(?:0x)?[0-9a-f]{1,16}', value, re.IGNORECASE):
        return int(value, 16)
    if type(value) is int and 0 < value < 2**64:
        return value
    return 0


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _configuration(root, path):
    try:
        path = path.resolve()
        if not path.is_relative_to(root.resolve()) or path.stat().st_size > 1024 * 1024:
            return {}
        return _mapping(json.loads(path.read_text(encoding='utf-8-sig')))
    except (OSError, RuntimeError, ValueError):
        return {}


def _render_engine(value):
    if not isinstance(value, str):
        return None
    name = re.sub(r'[^a-z0-9]', '', value.casefold())
    return {'vulkan': 'Vulkan', 'opengl': 'OpenGL', 'opengles': 'OpenGL ES', 'directx': 'DirectX',
            'dx11': 'DirectX 11', 'directx11': 'DirectX 11', 'd3d11': 'DirectX 11',
            'dx12': 'DirectX 12', 'directx12': 'DirectX 12', 'd3d12': 'DirectX 12'}.get(name)


def _memory_mib(value, *, gib=False):
    if not re.fullmatch(r'\d{1,7}(?:\.\d{1,6})?', str(value)):
        return None
    number = float(value) * (1024 if gib else 1)
    return round(number) if 0 < number <= 1024**2 else None


@lru_cache(maxsize=16)
def _ld_fps_option(adapter, executable_mtime):
    # Only accept options under the installed manager's indexed modify command.
    # Published LD9/14 help has no such option; globalsetting affects other instances.
    help_text = adapter.command([], allow_nonzero=True)
    usage = re.search(r'(?im)^\s*(?:(?:ld|dn)console(?:\.exe)?\s+)?modify[ \t]+'
                      r'([^\r\n]*(?:\r?\n[ \t]+(?:\[--|--)[^\r\n]*)*)', help_text)
    if usage and re.search(r'(?<![\w-])--index(?![\w-])', usage[1]) and not re.search(r'\bglobalsetting\b', usage[1], re.I):
        return next((opt for opt in ('--fps', '--framerate')
                     if re.search(r'(?<![\w-])' + re.escape(opt) + r'(?![\w-])', usage[1])), None)
    return None


@dataclass(frozen=True)
class Instance:
    vendor: str
    index: int
    name: str
    address: str
    running: bool
    pid: int = 0
    hwnd: int = 0

    def addresses(self):
        values = {self.address} if self.address else set()
        if self.vendor == 'ld':
            values.add(f'127.0.0.1:{5555 + 2 * self.index}')
        elif not self.running and not self.address:
            values.add(f'127.0.0.1:{16384 + 32 * self.index}')
        values.update(v.replace('127.0.0.1:', 'localhost:', 1) for v in tuple(values) if v.startswith('127.0.0.1:'))
        return sorted(values)

    def view(self):
        return {**{k: getattr(self, k) for k in ('vendor', 'index', 'name', 'address', 'running')},
                'aliases': self.addresses()}


@dataclass(frozen=True)
class EmulatorAdapter:
    vendor: str
    root: Path
    manager: Path

    def adb_path(self):
        return next((p for p in (self.manager.parent / 'adb.exe', self.root / 'adb.exe',
                                 self.root / 'shell/adb.exe') if p.is_file()), None)

    def command(self, args, *, allow_nonzero=False):
        try:
            result = run_command([str(self.manager), *args], capture_output=True, timeout=12)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(f'{self.vendor} 管理器命令超时') from error
        except OSError as error:
            raise RuntimeError(f'{self.vendor} 管理器不可用：{error}') from error
        output = result.stdout or (result.stderr if allow_nonzero else None) or b''
        if isinstance(output, bytes):
            try:
                output = output.decode('utf-8-sig')
            except UnicodeDecodeError:
                output = output.decode('gb18030', errors='replace')
        if result.returncode and not allow_nonzero:
            raise RuntimeError(f'{self.vendor} 管理器命令失败（{result.returncode}）')
        return output.strip()

    def instances(self):
        if self.vendor == 'mumu':
            raw = json.loads(self.command(['info', '-v', 'all']))
            rows = []
            if isinstance(raw, dict) and 'index' in raw:
                records = [(raw['index'], raw)]
            elif isinstance(raw, dict):
                records = raw.items()
            elif isinstance(raw, list):
                records = [(d.get('index'), d) for d in raw if isinstance(d, dict)]
            else:
                raise ValueError('MuMu 实例清单格式无效')
            for key, data in records:
                if not re.fullmatch(r'[0-9]{1,9}', str(key)) or not isinstance(data, dict):
                    continue
                i = int(key)
                port = data.get('adb_port')
                address = (f'127.0.0.1:{int(port)}' if re.fullmatch(r'[0-9]{1,5}', str(port))
                           and 0 < int(port) <= 65535 and data.get('adb_host_ip') in ('127.0.0.1', 'localhost') else '')
                window = (_hex_window_handle(data.get('main_wnd'))
                          or _positive_integer(data.get('window_handle'), data.get('hwnd'))
                          or _hex_window_handle(data.get('render_wnd')))
                rows.append(Instance(self.vendor, i, data.get('name') or f'MuMu {i}', address,
                                     data.get('is_android_started') is True,
                                     _positive_integer(data.get('player_pid'), data.get('main_pid'), data.get('pid')),
                                     window))
            return rows
        rows = []
        for fields in csv.reader(self.command(['list2']).splitlines()):
            if len(fields) < 7 or not re.fullmatch(r'[0-9]{1,9}', fields[0]):
                continue
            i = int(fields[0])
            if not all(re.fullmatch(r'-?[0-9]{1,20}', fields[n]) for n in (2, 4, 5)):
                continue
            rows.append(Instance('ld', i, fields[1], f'emulator-{5554 + 2 * i}', fields[4] == '1',
                                 max(0, int(fields[5])), max(0, int(fields[2]))))
        return rows

    def control(self, index, action):
        if type(index) is not int or index < 0 or action not in ('launch', 'shutdown', 'restart', 'hide_window', 'show_window'):
            raise ValueError('模拟器索引或操作无效')
        if self.vendor == 'mumu':
            result = self.command(['control', '-v', str(index), action])
            if result.startswith(('{', '[')):
                pending = [json.loads(result)]
                while pending:
                    node = pending.pop()
                    if isinstance(node, dict):
                        for field in ('errcode', 'error_code'):
                            if node.get(field) not in (None, 0, '0'):
                                raise RuntimeError(f'MuMu 操作失败 {node[field]} {node.get("errmsg", "")}')
                        pending.extend(node.values())
                    elif isinstance(node, list):
                        pending.extend(node)
            return
        verb = {'launch': 'launch', 'shutdown': 'quit', 'restart': 'reboot'}.get(action)
        if verb:
            self.command([verb, '--index', str(index)])
        else:
            import ctypes
            from ctypes import wintypes
            deadline = time.monotonic() + 20
            windows = ctypes.WinDLL('user32')
            windows.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
            windows.ShowWindowAsync.argtypes = (wintypes.HWND, ctypes.c_int)
            while time.monotonic() < deadline:
                row = next((r for r in self.instances() if r.index == index and r.hwnd and r.pid), None)
                pid = wintypes.DWORD()
                if row and windows.GetWindowThreadProcessId(row.hwnd, ctypes.byref(pid)) and pid.value == row.pid:
                    windows.ShowWindowAsync(row.hwnd, 9 if action == 'show_window' else 0)
                    return
                time.sleep(.25)
            raise TimeoutError('未能确认雷电实例窗口')

    def launch(self, index, *, headless=False):
        self.control(index, 'launch')
        if headless and self.vendor == 'mumu':
            deadline = time.monotonic() + 20
            while True:
                try:
                    self.control(index, 'hide_window')
                    return
                except RuntimeError as error:
                    if time.monotonic() >= deadline:
                        raise TimeoutError('未能隐藏 MuMu 实例窗口') from error
                    time.sleep(.25)
        elif headless:
            self.control(index, 'hide_window')

    def shutdown(self, index):
        self.control(index, 'shutdown')

    def restart(self, index):
        self.control(index, 'restart')

    def frame_rate(self, index, value=None):
        if type(index) is not int or index < 0 or (value is not None and (type(value) is not int or not 10 <= value <= 480)):
            raise ValueError('模拟器索引或帧率无效')
        if self.vendor == 'ld':
            option = _ld_fps_option(self, self.manager.stat().st_mtime_ns)
            if option is None:
                raise NotImplementedError('此雷电管理器未声明逐实例帧率设置')
            original = self._ld_read_fps(index)
            if value is None or value == original:
                return original
            self.command(['modify', '--index', str(index), option, str(value)])
            if self._ld_read_fps(index) != value:
                raise RuntimeError('雷电实例帧率读回与请求不一致')
            return value
        if self.vendor != 'mumu':
            raise NotImplementedError('当前模拟器管理器未提供逐实例帧率接口')
        args = ['setting', '-v', str(index), '-k', 'max_frame_rate']
        if value is not None:
            self.command([*args, '-val', str(value)])
        raw = json.loads(self.command(args))
        if isinstance(raw, dict) and str(index) in raw:
            raw = raw[str(index)]
        fps = _positive_integer(raw.get('max_frame_rate') if isinstance(raw, dict) else raw)
        if not 10 <= fps <= 480 or (value is not None and fps != value):
            raise RuntimeError('未能确认模拟器帧率配置')
        return fps

    def _ld_read_fps(self, index):
        path = (self.root / 'vms' / 'config' / f'leidian{index}.config').resolve()
        if not path.is_relative_to(self.root.resolve()) or not path.is_file() or path.stat().st_size > 1024 * 1024:
            raise ValueError('雷电实例帧率配置不可读取')
        try:
            fields = json.loads(path.read_text(encoding='utf-8-sig'))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError('雷电实例帧率配置格式无效') from exc
        fps = _positive_integer(fields.get('basicSettings.fps')) if isinstance(fields, dict) else 0
        if not 10 <= fps <= 480:
            raise ValueError('雷电实例未提供有效的当前帧率')
        return fps

    def graphics(self, index):
        """Read the instance's saved graphics configuration without using vendor setters."""
        result = {'engine': None, 'fps_limit': None, 'memory_mib': None}
        if type(index) is not int or index < 0:
            return result
        if self.vendor == 'mumu':
            candidates = sorted((self.root / 'vms').glob(f'MuMuPlayer-*-{index}/configs'))
            if len(candidates) != 1:
                return result
            config = candidates[0]
            saved = _mapping(_configuration(self.root, config / 'customer_config.json').get('setting'))
            modes = _mapping(_mapping(saved.get('render')).get('mode'))
            selection = modes.get('choose')
            if isinstance(selection, str):
                result['engine'] = _render_engine(modes.get(selection.rsplit('.', 1)[-1], selection))
            frame = _mapping(saved.get('frame_setting'))
            applied = _mapping(_configuration(self.root, config / 'shell_config.json').get('renderer'))
            fps = _positive_integer(frame.get('desired_framerate'), applied.get('fps_limit_real'), applied.get('fps_limit'))
            vm = _mapping(_configuration(self.root, config / 'vm_config.json').get('vm'))
            result['memory_mib'] = _memory_mib(vm.get('memory'), gib=True)
        elif self.vendor == 'ld':
            config = _configuration(self.root, self.root / 'vms/config' / f'leidian{index}.config')
            fps = _positive_integer(config.get('basicSettings.fps'))
            result['memory_mib'] = _memory_mib(config.get('advancedSettings.memory'))
            result['engine'] = (_render_engine(config.get('graphicsSettings.renderMode'))
                                or _render_engine(config.get('advancedSettings.renderMode')))
        else:
            return result
        result['fps_limit'] = fps if 1 <= fps <= 1000 else None
        return result

    def extras(self, instance):
        values = {'enable': True, 'path': str(self.root), 'index': instance.index}
        if self.vendor == 'ld':
            values['pid'] = instance.pid
        return {'extras': {self.vendor: values}}


def registry_roots():
    try:
        import winreg
    except ImportError:
        return []
    parent = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
    entries = [('mumu', parent + '\\' + name, 'InstallLocation') for name in (
        'MuMuPlayer', 'MuMuPlayer-12.0', 'MuMuPlayerGlobal-12.0', 'MuMuNxDevice')]
    entries += [('ld', parent + '\\' + name, 'InstallLocation') for name in ('LDPlayer9', 'LDPlayer', '雷电模拟器9')]
    entries += [('ld', r'SOFTWARE\leidian\ldplayer9', 'InstallDir')]
    roots = set()
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            for vendor, key, field in entries:
                try:
                    with winreg.OpenKey(hive, key, access=winreg.KEY_READ | view) as opened:
                        location, _ = winreg.QueryValueEx(opened, field)
                except OSError:
                    continue
                if isinstance(location, str) and (root := Path(location.strip('" '))).is_absolute():
                    roots.add((vendor, root.resolve()))
    return sorted(roots)


def adapters():
    result = []
    for vendor, root in registry_roots():
        names = (('nx_main/MuMuManager.exe', 'shell/MuMuManager.exe', 'MuMuManager.exe') if vendor == 'mumu'
                 else ('ldconsole.exe', 'dnconsole.exe'))
        manager = next((root / name for name in names if (root / name).is_file()), None)
        if manager:
            result.append(EmulatorAdapter(vendor, root, manager))
    return result


def installed_adbs():
    return [path.resolve() for adapter in adapters() if (path := adapter.adb_path())]


def inventory():
    rows = []
    for adapter in adapters():
        try:
            rows.extend((adapter, instance) for instance in adapter.instances())
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError, csv.Error) as error:
            logging.getLogger(__name__).warning('%s 实例清单不可用：%s', adapter.vendor, error)
    return rows


def match_address(address, *, include_stopped=False):
    if not re.fullmatch(r'(?:(?:127\.0\.0\.1|localhost):\d+|emulator-\d+)', address):
        return None
    matches = []
    for adapter, row in inventory():
        if not row.running and not include_stopped:
            continue
        if address in row.addresses():
            matches.append((adapter, row))
    return matches[0] if len(matches) == 1 else None


def input_mumu_text(android_controller, package, text):
    """Type into the main window of the same running MuMu instance as the ADB controller."""
    transport = getattr(android_controller, 'transport', None)
    if os.name != 'nt' or not transport or not package:
        return False

    import ctypes
    from maa.controller import Win32Controller
    from maa.define import MaaWin32InputMethodEnum

    from .adb import release_controller, wait_job
    from .bootstrap import foreground_package

    adb_path, address = transport
    match = match_address(address)
    if not match:
        return False
    _, instance = match
    if instance.vendor != 'mumu' or not instance.hwnd or not instance.pid:
        return False
    owner = ctypes.c_ulong()
    if not ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(instance.hwnd), ctypes.byref(owner)):
        return False
    if owner.value != instance.pid:
        return False

    window = None
    try:
        method = MaaWin32InputMethodEnum.SendMessage
        window = Win32Controller(instance.hwnd, mouse_method=method, keyboard_method=method)
        if not wait_job(window.post_connection(), timeout_s=3).succeeded:
            return False
        if foreground_package(address, adb_path) != package:
            return False
        return bool(wait_job(window.post_input_text(text), timeout_s=3).succeeded)
    except (OSError, RuntimeError, ValueError):
        return False
    finally:
        if window is not None:
            release_controller(window)


def read_boot_id(path, address):
    value = adb([str(path), '-s', address, 'shell', 'cat', '/proc/sys/kernel/random/boot_id'], timeout=3).lower()
    return value if re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value) else ''


def wait_for_boot(path, address, *, timeout=120, stopping=None, previous_boot_id=None):
    """Wait for a completed boot and verify a new boot after a restart.

    An empty previous ID means ADB was unavailable before reboot. Require an
    observable boot-in-progress state in that case.
    """
    deadline = time.monotonic() + timeout
    saw_booting = False
    while time.monotonic() < deadline:
        if stopping is not None and stopping():
            raise InterruptedError('已停止等待模拟器启动')
        try:
            boot_id = read_boot_id(path, address) if previous_boot_id is not None else ''
            if adb([str(path), '-s', address, 'shell', 'getprop', 'sys.boot_completed'], timeout=3) != '1':
                saw_booting = True
            elif previous_boot_id is None or (boot_id and (boot_id != previous_boot_id if previous_boot_id else saw_booting)):
                return
        except AdbError as error:
            transient = re.search(r'\b(?:closed|authorizing)\b', str(error), re.IGNORECASE)
            if error.code not in ('DEVICE_OFFLINE', 'DAEMON_HUNG') and not (error.code == 'ADB_ERROR' and transient):
                raise
            if ':' in address:
                try:
                    adb([str(path), 'connect', address], timeout=3)
                except AdbError:
                    pass
        time.sleep(.5)
    raise TimeoutError(f'{address} 安卓系统启动超时')
