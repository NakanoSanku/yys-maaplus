"""Protect local notification credentials with current-user Windows DPAPI."""
from base64 import b64decode, b64encode
import ctypes
from ctypes import wintypes
import json
import os


_ENVELOPE = 'windows-dpapi-v1'
_MAX_STORAGE = 2 * 1024 * 1024
_SECRET_KEYS = ('token', 'url', 'headers', 'uid', 'signing_secret', 'password',
                'secret_key', 'access_key', 'archive_password', 'session_token', 'verification_token')

LOCKED_MESSAGE = '当前 Windows 用户无法解密原机密钥，请重新输入凭据或确认重置。'


class VaultLocked(OSError):
    """A valid DPAPI envelope cannot be opened by the current user."""

    def __init__(self):
        super().__init__(LOCKED_MESSAGE)


def available():
    return os.name == 'nt'


class _Blob(ctypes.Structure):
    _fields_ = (('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte)))


def _crypt(payload, *, decrypt):
    if not available():
        raise OSError('此通知密钥文件需要原 Windows 用户的 DPAPI')
    crypt32 = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    source = (ctypes.c_ubyte * len(payload)).from_buffer_copy(payload)
    incoming, outgoing = _Blob(len(payload), source), _Blob()
    operation = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    operation.argtypes = (ctypes.POINTER(_Blob), ctypes.c_void_p if decrypt else wintypes.LPCWSTR,
                          ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                          ctypes.POINTER(_Blob))
    operation.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = (ctypes.c_void_p,)
    kernel32.LocalFree.restype = ctypes.c_void_p
    # Default scope is the logged-on Windows user. Never prompt from the service.
    if not operation(ctypes.byref(incoming), None, None, None, None, 1, ctypes.byref(outgoing)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(outgoing.data, outgoing.size)
    finally:
        kernel32.LocalFree(outgoing.data)


def has_credentials(values):
    return (any(values.get(key) for key in _SECRET_KEYS)
            or any(has_credentials(options) for options in values.get('channels', {}).values()))


def wrap(values):
    if not available() or not has_credentials(values):
        return values
    payload = json.dumps(values, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    if len(payload) > _MAX_STORAGE:
        raise ValueError('推送设置超出密钥金库大小限制')
    return {'vault': _ENVELOPE, 'protected': b64encode(_crypt(payload, decrypt=False)).decode('ascii')}


def unwrap(raw):
    if not isinstance(raw, dict):
        raise ValueError('通知文件格式无效')
    if 'vault' not in raw:
        return raw, False
    value = raw.get('protected')
    if (raw.keys() != {'vault', 'protected'} or raw['vault'] != _ENVELOPE
            or not isinstance(value, str) or len(value) > _MAX_STORAGE * 2):
        raise ValueError('通知密钥金库格式无效')
    encrypted = b64decode(value, validate=True)
    try:
        plain = _crypt(encrypted, decrypt=True)
    except OSError as error:
        raise VaultLocked() from error
    if len(plain) > _MAX_STORAGE:
        raise ValueError('通知密钥金库超出大小限制')
    payload = json.loads(plain)
    if not isinstance(payload, dict):
        raise ValueError('通知密钥金库内容无效')
    return payload, True
