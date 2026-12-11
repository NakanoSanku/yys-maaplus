"""Target only the windows and audio sessions of configured emulator instances."""
import ctypes
from concurrent.futures import ThreadPoolExecutor
from ctypes import POINTER, Structure, byref, c_int, c_long, sizeof
from ctypes import wintypes
from math import ceil
import os


def layout_rects(area, count, layout):
    left, top, right, bottom = area
    width, height = right - left, bottom - top
    if layout == 'right':
        left += width // 2
        width = right - left
    cols = 1 if layout == 'right' or count < 2 else 2
    rows = max(1, ceil(count / cols))
    for index in range(count):
        row, column = divmod(index, cols)
        x, y = left + width * column // cols, top + height * row // rows
        w = left + width * (column + 1) // cols - x
        h = top + height * (row + 1) // rows - y
        yield x, y, w, h


class _Monitor(Structure):
    _fields_ = [('size', wintypes.DWORD), ('screen', wintypes.RECT), ('work', wintypes.RECT), ('flags', wintypes.DWORD)]


class _Windows:
    def __init__(self):
        if os.name != 'nt':
            raise ValueError('模拟器窗口操作需要 Windows')
        self.api = ctypes.WinDLL('user32', use_last_error=True)
        self.window_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self.monitor_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                                   POINTER(wintypes.RECT), wintypes.LPARAM)
        self.api.EnumWindows.argtypes = (self.window_callback, wintypes.LPARAM)
        self.api.EnumDisplayMonitors.argtypes = (wintypes.HDC, POINTER(wintypes.RECT), self.monitor_callback, wintypes.LPARAM)
        self.api.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, POINTER(_Monitor))
        self.api.GetWindowThreadProcessId.argtypes = (wintypes.HWND, POINTER(wintypes.DWORD))
        self.api.GetWindowRect.argtypes = (wintypes.HWND, POINTER(wintypes.RECT))
        self.api.IsWindowVisible.argtypes = (wintypes.HWND,)
        self.api.GetWindowLongW.argtypes = (wintypes.HWND, c_int)
        self.api.GetWindowLongW.restype = c_long
        self.api.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, c_int)
        self.api.ShowWindowAsync.argtypes = (wintypes.HWND, c_int)
        self.api.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, c_int, c_int, c_int, c_int, wintypes.UINT)

    def _process(self, window):
        value = wintypes.DWORD()
        self.api.GetWindowThreadProcessId(window, byref(value))
        return value.value

    def _eligible(self, hwnd, pid, *, require_visible):
        if (self._process(hwnd) != pid or (require_visible and not self.api.IsWindowVisible(hwnd))
                or self.api.GetWindowLongW(hwnd, -20) & 0x80):  # GWL_EXSTYLE / WS_EX_TOOLWINDOW
            return False
        name = ctypes.create_unicode_buffer(128)
        if not self.api.GetClassNameW(hwnd, name, len(name)):
            return False
        return name.value.casefold() not in ('ime', 'msctfime ui', 'tooltips_class32', '#32768')

    def window(self, instance):
        if not instance.pid:
            return None
        if instance.hwnd and self._eligible(instance.hwnd, instance.pid, require_visible=False):
            return instance.hwnd
        candidates = []

        @self.window_callback
        def collect(hwnd, _state):
            if self._eligible(hwnd, instance.pid, require_visible=True):
                rect = wintypes.RECT()
                if self.api.GetWindowRect(hwnd, byref(rect)):
                    candidates.append(((rect.right - rect.left) * (rect.bottom - rect.top), hwnd))
            return True

        self.api.EnumWindows(collect, 0)
        return max(candidates)[1] if candidates and max(candidates)[0] > 0 else None

    def work_area(self, secondary):
        areas = []

        @self.monitor_callback
        def collect(monitor, _dc, _rect, _state):
            info = _Monitor(size=sizeof(_Monitor))
            if self.api.GetMonitorInfoW(monitor, byref(info)):
                rect = info.work
                areas.append((not bool(info.flags & 1), (rect.left, rect.top, rect.right, rect.bottom)))
            return True

        self.api.EnumDisplayMonitors(None, None, collect, 0)
        preferred = [rect for second, rect in areas if second == secondary]
        if not preferred:
            raise ValueError('找不到所选显示器')
        return preferred[0]

    def apply(self, instance, hwnd, *, box=None, show=None):
        if self._process(hwnd) != instance.pid:
            raise ValueError('模拟器窗口句柄已变更，请刷新后重试')
        if show is not None:
            self.api.ShowWindowAsync(hwnd, show)
        if box is not None and not self.api.SetWindowPos(hwnd, None, *box, 0x14):
            raise ctypes.WinError(ctypes.get_last_error())


def configured_instances(devices):
    from .adb import serial_key
    from .emulators import inventory

    addresses = {serial_key(device['serial']) for device in devices if device.get('enabled')}
    result = []
    for adapter, row in inventory():
        serials = {row.address}
        if row.vendor == 'ld':
            serials.add(f'127.0.0.1:{5555 + row.index * 2}')
        if row.running and row.address and serials & addresses:
            result.append((adapter, row))
    if len({row.address for _, row in result}) != len(result):
        raise ValueError('多个模拟器实例报告同一地址')
    return result


def show_instance(adapter, instance, *, visible):
    if instance.vendor == 'mumu':
        adapter.control(instance.index, 'show_window' if visible else 'hide_window')
        return
    api = _Windows()
    if not (handle := api.window(instance)):
        raise ValueError('找不到该模拟器窗口')
    api.apply(instance, handle, show=9 if visible else 0)


def show_configured_windows(devices, *, visible):
    for adapter, instance in configured_instances(devices):
        show_instance(adapter, instance, visible=visible)


def _changed_com_mode(error):
    code = getattr(error, 'winerror', None) or getattr(error, 'hresult', None)
    return isinstance(code, int) and code & 0xFFFFFFFF == 0x80010106  # RPC_E_CHANGED_MODE


def _mute_on_current_thread(process_ids, muted):
    try:
        from comtypes import CoInitialize, CoUninitialize
        from pycaw.pycaw import AudioUtilities
    except ImportError:
        raise ValueError('模拟器静音需要安装 desktop 可选依赖') from None
    initialized = False
    try:
        CoInitialize()
        initialized = True
    except Exception as error:
        if not _changed_com_mode(error):
            raise
    try:
        matches = [session for session in AudioUtilities.GetAllSessions() if session.ProcessId in process_ids]
        for session in matches:
            session.SimpleAudioVolume.SetMute(int(muted), None)
        return len(matches)
    finally:
        if initialized:
            CoUninitialize()


def mute_processes(process_ids, muted):
    try:
        return _mute_on_current_thread(process_ids, muted)
    except Exception as error:
        if not _changed_com_mode(error):
            raise
        # comtypes can fail during its first import on a thread already in MTA.
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='yys-emulator-audio') as executor:
            return executor.submit(_mute_on_current_thread, process_ids, muted).result()


def configure_windows(devices, *, layout=None, mute=None):
    if layout not in (None, 'grid', 'right', 'secondary', 'minimize', 'restore') or type(mute) not in (type(None), bool):
        raise ValueError('模拟器布局或静音选项无效')
    instances = [row for _adapter, row in configured_instances(devices)]
    arranged = 0
    if layout is not None and instances:
        windows = _Windows()
        pairs = [(row, handle) for row in instances if (handle := windows.window(row))]
        if layout in ('minimize', 'restore'):
            for row, handle in pairs:
                windows.apply(row, handle, show=6 if layout == 'minimize' else 9)
        else:
            area = windows.work_area(layout == 'secondary')
            for (row, handle), box in zip(pairs, layout_rects(area, len(pairs), layout)):
                windows.apply(row, handle, box=box, show=9)
        arranged = len(pairs)
    known = {row.pid for row in instances if row.pid}
    return {'windows': arranged, 'sessions': mute_processes(known, mute) if known and mute is not None else 0}
