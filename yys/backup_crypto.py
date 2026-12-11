"""Password-encrypted portable backup envelopes."""
from os import urandom
from threading import BoundedSemaphore

MAGIC = b'YYSBAK\x01'
_SALT_BYTES = 16
_NONCE_BYTES = 12
_TAG_BYTES = 16
_KEY_WORKERS = BoundedSemaphore(2)


def _primitives():
    try:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    except ImportError as error:
        raise RuntimeError('无法加载 cryptography，请运行 uv sync 安装或修复备份加密依赖') from error
    return AESGCM, Scrypt, InvalidTag


def _key(password, salt, derive):
    if not isinstance(password, str) or not 8 <= len(password) <= 200:
        raise ValueError('加密备份口令须为 8 至 200 个字符')
    try:
        secret = password.encode('utf-8')
    except UnicodeError:
        raise ValueError('加密备份口令包含无效字符') from None
    # Fixed resource limits cannot be changed by an uploaded envelope.
    with _KEY_WORKERS:
        return derive(salt=salt, length=32, n=2**17, r=8, p=1).derive(secret)


def encrypt(data, password):
    AESGCM, Scrypt, _ = _primitives()
    salt, nonce = urandom(_SALT_BYTES), urandom(_NONCE_BYTES)
    header = MAGIC + salt + nonce
    return header + AESGCM(_key(password, salt, Scrypt)).encrypt(nonce, data, header)


def decrypt(data, password):
    start = len(MAGIC)
    nonce_start = start + _SALT_BYTES
    payload_start = nonce_start + _NONCE_BYTES
    if not data.startswith(MAGIC) or len(data) < payload_start + _TAG_BYTES:
        raise ValueError('加密备份文件格式无效')
    AESGCM, Scrypt, InvalidTag = _primitives()
    salt, nonce = data[start:nonce_start], data[nonce_start:payload_start]
    try:
        return AESGCM(_key(password, salt, Scrypt)).decrypt(nonce, data[payload_start:], data[:payload_start])
    except InvalidTag:
        raise ValueError('加密备份口令不正确或文件已损坏') from None
