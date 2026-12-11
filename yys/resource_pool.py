"""Shared immutable Maa bundles, invalidated by native directory change notifications."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import threading
from weakref import WeakValueDictionary


class _WindowsChanges:
    def __init__(self, directory):
        from ctypes import wintypes
        api = ctypes.WinDLL('kernel32', use_last_error=True)
        api.FindFirstChangeNotificationW.argtypes = (wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD)
        api.FindFirstChangeNotificationW.restype = wintypes.HANDLE
        for function in (api.FindNextChangeNotification, api.FindCloseChangeNotification):
            function.argtypes = (wintypes.HANDLE,)
            function.restype = wintypes.BOOL
        api.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        api.WaitForSingleObject.restype = wintypes.DWORD
        # FILE_NAME | DIR_NAME | SIZE | LAST_WRITE over the entire bundle.
        handle = api.FindFirstChangeNotificationW(str(directory), True, 0x1B)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        self.api, self.handle = api, handle

    def changed(self):
        if self.handle is None:
            return True
        status = self.api.WaitForSingleObject(self.handle, 0)
        if status == 258:  # WAIT_TIMEOUT
            return False
        if status != 0 or not self.api.FindNextChangeNotification(self.handle):
            raise ctypes.WinError(ctypes.get_last_error())
        return True

    def close(self):
        handle, self.handle = self.handle, None
        if handle is not None:
            self.api.FindCloseChangeNotification(handle)


class Bundle:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.resource = self.signature = self.watcher = None
        if os.name == 'nt':
            try:
                self.watcher = _WindowsChanges(path)
            except OSError:
                pass

    def __del__(self):
        self.close()

    def close(self):
        with self.lock:
            watcher, self.watcher = self.watcher, None
            if watcher is not None:
                watcher.close()
            self.resource = self.signature = None

    def changed(self):
        if self.watcher is not None:
            try:
                notified = self.watcher.changed()
                if not notified and self.signature is not None:
                    return False
            except OSError:
                self.watcher.close()
                self.watcher = None
        files = []
        for directory, _, names in os.walk(self.path):
            for name in names:
                path = Path(directory) / name
                info = path.stat()
                files.append((path, info.st_mtime_ns, info.st_size))
        files.sort()
        changed = files != self.signature
        self.signature = files
        return changed

    def get(self, loader):
        with self.lock:
            try:
                changed = self.changed()
            except OSError:
                changed = True
            if self.resource is None or changed:
                self.resource = None
                resource = loader(self.path)
                # Runtime owns custom wrappers with explicit close hooks.
                if not callable(getattr(resource, 'close', None)):
                    self.resource = resource
                return resource
            return self.resource


_bundles = WeakValueDictionary()
_lock = threading.Lock()


def shared_bundle(path, engine=None):
    path = Path(path).resolve()
    with _lock:
        key = path, getattr(engine, 'inference_ep', engine)
        bundle = _bundles.get(key)
        if bundle is None:
            bundle = _bundles[key] = Bundle(path)
        return bundle
